"""Project planner API: the two functions every project task calls to plan or measure travel.

  plan(start, goals, ...) -> {"route": [cells], "cost", "base_cost", "moves", "expanded", "status", "fuel_left"}
  cost(a, b, ...)         -> cheapest one-way-aware travel cost from a to b

Both wrap the OEL code (DeliveryProblem, A* with our heuristic, cost_to) without changing it.
Why a thin wrapper: the brief asks for plan(start, goals) and cost(a, b) so that the CSP, the risk model,
the control tower and the dispatcher never touch the search code directly.
"""
import hashlib
import heapq
import math
from copy import copy

import numpy as np

import search
from heuristics import Heuristics, cost_to
from search import DeliveryProblem
from world import World

_WORLD = {}
_VIEWS = {}       # (world id, costs key, blocked) -> World view
_TABLES = {}      # (world id, costs key, blocked, target) -> {cell: cost to target}


def default_world():
    """One shared World (instance.json + config.yaml), built on first use."""
    if "w" not in _WORLD:
        _WORLD["w"] = World()
    return _WORLD["w"]


def _costs_key(costs):
    """Stable key for a cost grid. Why a hash, not id(): callers often rebuild an equal grid,
    and the cache must still hit; a changed grid must miss."""
    if costs is None:
        return None
    return hashlib.sha1(np.ascontiguousarray(costs, dtype=float).tobytes()).hexdigest()


def view(world=None, costs=None, blocked=()):
    """A shallow copy of the world with a per-cell cost grid and blocked cells (treated as obstacles).
    Why a copy: every OEL function reads world.cost / world.grid, so they all respect risk costs and
    road closures without any change. The original world is never modified."""
    w = world or default_world()
    blocked = frozenset(map(tuple, blocked))
    key = (id(w), _costs_key(costs), blocked)
    if costs is None and not blocked:
        return w
    if key not in _VIEWS:
        v = copy(w)
        if costs is not None:
            v.cost = np.asarray(costs, dtype=float).tolist()
        if blocked:
            v.grid = [row[:] for row in w.grid]
            v.cost = [row[:] for row in v.cost]
            for r, c in blocked:
                v.grid[r][c] = -1
                v.cost[r][c] = math.inf
        _VIEWS[key] = v
    return _VIEWS[key]


class _EndProblem(DeliveryProblem):
    """DeliveryProblem that must also finish at `end` (e.g. back at the depot) after the last delivery.
    Why: a fleet trip is depot -> parcels -> depot. The heuristic stays admissible because it ignores the
    return leg (it only under-estimates)."""

    def __init__(self, world, end, **kw):
        super().__init__(world, **kw)
        self.end = tuple(end)

    def is_goal(self, s):
        return super().is_goal(s) and s[0] == self.end


def plan(start, goals, *, costs=None, fuel=None, delivered=(), algorithm="astar", blocked=(), end=None,
         world=None, capacity=None, max_expanded=None, check_only=False):
    """Route from start through every goal (any order), optionally ending at `end`.

    - one-way streets, fuel and Heavy Cargo come from the OEL DeliveryProblem (burn = 1 + goals still on board);
    - costs: optional per-cell cost grid (risk-aware costs); the route minimises it;
    - blocked: cells closed for this call (road closure);
    - delivered: goals already delivered (not on board any more);
    - check_only: only answer "is there a fuel-feasible route?" ({"status": "ok" | "no_solution"}).
    Returns route cells, cost on the given grid, plain terrain cost, moves, nodes expanded, status, fuel left.
    Why both costs: risk-aware routing optimises c', but reports must also show the real distance."""
    w = view(world, costs, blocked)
    goals = [tuple(g) for g in goals]
    done = frozenset(i for i, g in enumerate(goals) if g in set(map(tuple, delivered)))
    kw = dict(start=start, stops=goals, fuel=fuel, done=done, capacity=capacity)
    p = _EndProblem(w, end, **kw) if end is not None else DeliveryProblem(w, **kw)
    if not goals and end is None:
        return {"route": [tuple(start)], "cost": 0.0, "base_cost": 0.0, "moves": 0, "expanded": 0, "status": "ok",
                "fuel_left": p.start_fuel}
    if not goals:                       # just drive to `end`: the start counts as an (already delivered) stop
        p = _EndProblem(w, end, start=start, stops=[tuple(start)], fuel=fuel, capacity=capacity)
    if check_only:                      # yes/no only: dominance check, milliseconds instead of a full A*
        return {"status": "ok" if fuel_feasible_fast(p) else "no_solution"}
    H = heuristics(p, w, costs, blocked)
    h = H.ours if end is None else _with_return(H, _table(w, costs, blocked, "cost", tuple(end)))
    fn = {"astar": lambda: search.astar(p, h, max_expanded=max_expanded),
          "ucs": lambda: search.ucs(p, max_expanded=max_expanded),
          "greedy": lambda: search.greedy(p, h, max_expanded=max_expanded),
          "weighted_astar": lambda: search.weighted_astar(p, h, max_expanded=max_expanded),
          "bfs": lambda: search.bfs(p, max_expanded=max_expanded)}
    if algorithm not in fn:
        raise ValueError(f"unknown algorithm {algorithm!r}; use one of {sorted(fn)}")
    r = fn[algorithm]()
    if r["status"] != "ok":
        return {"route": None, "cost": None, "base_cost": None, "moves": None, "expanded": r["expanded"],
                "status": r["status"], "fuel_left": None}
    route = [s[0] for s in r["path"]]
    base = default_world() if world is None else world
    return {"route": route, "cost": r["cost"], "base_cost": sum(base.cost[x][y] for x, y in route[1:]),
            "moves": r["moves"], "expanded": r["expanded"], "status": "ok", "fuel_left": r["path"][-1][2],
            "states": r["path"]}


def heuristics(p, w, costs=None, blocked=frozenset()):
    """Our OEL heuristic (Heuristics) for problem p, built from the cached tables instead of fresh Dijkstra/BFS runs.
    Same fields, same values as Heuristics(p); only faster. Why: the fleet simulation replans after every slip, and
    building the tables (one Dijkstra per stop) was most of the time of each replan."""
    h = Heuristics.__new__(Heuristics)
    h.p, h.min_cost, h._mst_cache = p, w.min_cost, {}
    h.D = [_table(w, costs, blocked, "cost", t) for t in p.stops]
    k = len(p.stops)
    h.edge = [[min(h.D[j].get(p.stops[i], math.inf), h.D[i].get(p.stops[j], math.inf)) for j in range(k)] for i in range(k)]
    h.steps_station = _table(w, costs, blocked, "steps", tuple(sorted(w.stations))) if w.stations else {}
    h.steps_stop = [_table(w, costs, blocked, "steps", (t,)) for t in p.stops]
    return h


def _with_return(H, to_end):
    """Our heuristic for a trip that must end at `end` (the depot): nearest undelivered stop + MST over the undelivered
    stops + the cheapest last leg from one of them to `end`; after the last delivery, the true cost to `end`.
    Admissible: the three parts are disjoint pieces of any remaining route (pos -> first stop, the stops, last stop -> end).
    Why: with h = 0 on the way home, A* searched the return leg like UCS over (cell, delivered, fuel) states."""
    p = H.p

    def h(s):
        if H.fuel_dead(s):
            return math.inf
        left = p.all_done - s[1]
        if not left:
            return to_end.get(s[0], math.inf)
        return H.ours_no_fuel(s) + min(to_end.get(p.stops[i], math.inf) for i in left)
    return h


def _table(w, costs, blocked, kind, target):
    """Cached reverse table on view w: 'cost' = cost_to(target) (Dijkstra), 'steps' = fewest moves to any of target."""
    from heuristics import steps_to_any
    key = (id(w), _costs_key(costs), frozenset(map(tuple, blocked)), kind, target)
    if key not in _TABLES:
        _TABLES[key] = cost_to(w, target) if kind == "cost" else steps_to_any(w, list(target))
    return _TABLES[key]


def fuel_feasible_fast(p):
    """Same answer as search.fuel_feasible (is there ANY fuel-feasible plan?), but settles each (cell, delivered) label
    once: labels are expanded most-fuel-first (a max-heap), like Dijkstra on fuel.
    Why it is correct: a move only lowers fuel, except entering a station, which sets it to the capacity at once; so
    when a label is popped no later path can reach it with more fuel. Why: the OEL version (FIFO + re-pushing improved
    labels) took ~200 ms on an infeasible fleet trip; the CSP checks thousands of trips."""
    s0 = p.initial_state()
    best, heap = {(s0[0], s0[1]): s0[2]}, [(-s0[2], 0, s0)]
    tie = 0
    while heap:
        f, _, s = heapq.heappop(heap)
        if -f < best[(s[0], s[1])]:
            continue
        if p.is_goal(s):
            return True
        for _, s2, _ in p.successors(s):
            if s2[2] > best.get((s2[0], s2[1]), -1):
                best[(s2[0], s2[1])] = s2[2]
                tie += 1
                heapq.heappush(heap, (-s2[2], tie, s2))
    return False


def cost(a, b, *, costs=None, blocked=(), world=None):
    """Cheapest one-way-aware travel cost from a to b (math.inf if b cannot be reached).
    Cached: one reverse-Dijkstra table per target, per (cost grid, blocked set). Why per target: one
    Dijkstra gives the cost from EVERY cell to b, so all later cost(x, b) calls are dictionary lookups."""
    return _table(view(world, costs, blocked), costs, blocked, "cost", tuple(b)).get(tuple(a), math.inf)


def clear_cache():
    """Drop the cached views and tables (e.g. after config.yaml changed in a live session)."""
    _VIEWS.clear()
    _TABLES.clear()
    _WORLD.clear()
