"""Part B: the delivery search problem and from-scratch BFS, UCS, DLS, IDS, Greedy, A*, weighted A*.

State = (position, frozenset of delivered stop indices, fuel left).
All algorithms take the same DeliveryProblem and return the same result dict, so they can be
compared on nodes expanded, runtime, peak memory and solution cost.
"""
import heapq
import time
import tracemalloc
from collections import deque

INF = float("inf")
# 'Avoid terrain X' is soft: entering an avoided cell costs this much extra in the search. 100 is much
# larger than a typical detour on a 20x20 map, so A* mainly minimises the number of avoided cells, then cost.
# Why soft: on our instance every terrain type is unavoidable for some stop (a hard block = no plan).
AVOID_PENALTY = 100


class DeliveryProblem:
    """Common Problem interface: initial_state(), is_goal(s), successors(s).
    Why one class for every algorithm: the algorithms differ only in the ORDER they expand
    states; the state space (with fuel, one-way and Heavy Cargo rules) must be identical."""

    def __init__(self, world, start=None, stops=None, capacity=None, fuel=None, done=frozenset(), reserve=0,
                 order=(), avoid=frozenset(), min_final_fuel=0):
        self.w = world
        self.start = tuple(start) if start else world.start
        self.stops = [tuple(s) for s in stops] if stops else list(world.stops)
        self.idx = {s: i for i, s in enumerate(self.stops)}
        self.capacity = world.capacity if capacity is None else capacity
        self.start_fuel = self.capacity if fuel is None else fuel     # simulator replans with partial fuel
        self.start_done = frozenset(done)                               # ... and with some stops already delivered
        self.all_done = frozenset(range(len(self.stops)))
        self.reserve = reserve      # keep at least this much fuel after every move (except on arriving at a station)
        # Dispatcher constraints (Part D). They only remove plans or raise step costs, so our heuristic
        # (a lower bound on plain terrain cost) stays admissible.
        self.order = [self.idx[tuple(s)] for s in order]   # these stops must be delivered first, in this sequence
        self.avoid = frozenset(map(tuple, avoid))          # cells to avoid (e.g. 'avoid mud'): SOFT, +AVOID_PENALTY each
        self.min_final_fuel = min_final_fuel               # fuel required when the last parcel is delivered

    def can_deliver(self, i, done):
        """Order rule: a stop in `order` needs every earlier one in `order` delivered; any other stop
        needs ALL of `order` delivered. Entering a stop that may not be delivered yet just passes through."""
        if i in self.order:
            return all(j in done for j in self.order[:self.order.index(i)])
        return all(j in done for j in self.order)

    def initial_state(self):
        """Start cell, already-delivered stops (+ the start cell if it is a stop), current fuel."""
        done = self.start_done | ({self.idx[self.start]} if self.start in self.idx else set())
        return (self.start, frozenset(done), self.start_fuel)

    def is_goal(self, s):
        """Goal = every stop delivered (and at least min_final_fuel left, if the dispatcher asked).
        No return to depot: the brief doesn't require it."""
        return s[1] == self.all_done and s[2] >= self.min_final_fuel

    def successors(self, s):
        """Yield (action, next_state, step_cost).
        Why each rule lives here: one-way legality comes from world.moves(); Heavy Cargo burn
        uses parcels on board BEFORE the move; a move that would need more fuel than we have
        simply does not exist (that is how 'running out' becomes impossible in a plan)."""
        pos, done, fuel = s
        burn = self.w.burn(len(self.stops) - len(done))
        if fuel < burn:
            return
        for nxt, d in self.w.moves(pos):
            f = self.capacity if nxt in self.w.stations else fuel - burn
            i = self.idx.get(nxt)
            nd = done | {i} if i is not None and (not self.order or self.can_deliver(i, done)) else done
            if f < self.reserve and nd != self.all_done:
                continue                      # safety reserve (simulator only; 0 in Part B)
            yield d, (nxt, nd, f), self.w.cost[nxt[0]][nxt[1]] + (AVOID_PENALTY if nxt in self.avoid else 0)

    def path_cost(self, states):
        """Terrain cost of a state path (cost of entering each cell after the first)."""
        return sum(self.w.cost[r][c] for (r, c), _, _ in states[1:])


def _result(status, states=None, expanded=0, problem=None, **extra):
    """Uniform result dict. Why: experiment tables read the same keys from every algorithm."""
    cost = problem.path_cost(states) if states else None
    return {"status": status, "path": states, "cost": cost, "moves": len(states) - 1 if states else None,
            "expanded": expanded, **extra}


def _rebuild(parent, s):
    """Follow parent links back to the start. Why parents, not stored paths: one pointer per state
    instead of one whole path per frontier node (much less memory)."""
    out = []
    while s is not None:
        out.append(s)
        s = parent[s]
    return out[::-1]


# ---------------------------------------------------------------- uninformed: BFS
def bfs(problem, max_expanded=None, **_):
    """Breadth-first GRAPH search: fewest MOVES, not lowest cost (terrain costs differ).
    Goal test when a node is generated, the standard BFS trick that saves one whole layer."""
    start = problem.initial_state()
    if problem.is_goal(start):
        return _result("ok", [start], 0, problem)
    parent, frontier, expanded = {start: None}, deque([start]), 0
    while frontier:
        s = frontier.popleft()
        expanded += 1
        if max_expanded and expanded > max_expanded:
            return _result("node_limit", None, expanded, problem)
        for _, s2, _ in problem.successors(s):
            if s2 not in parent:                       # parent dict doubles as the explored set
                parent[s2] = s
                if problem.is_goal(s2):
                    return _result("ok", _rebuild(parent, s2), expanded, problem, stored=len(parent))
                frontier.append(s2)
    return _result("no_solution", None, expanded, problem)


# ---------------------------------------------------------------- best-first family: UCS, Greedy, A*
def best_first(problem, f, max_expanded=None, max_stored=None):
    """Generic best-first graph search; f(g, s) is the priority.
    UCS: f=g. Greedy: f=h. A*: f=g+h. Weighted A*: f=g+w*h.
    Ties on f are broken by LARGER g (deeper node first), which avoids expanding whole
    plateaus of equal-f states. Goal test on EXPANSION (not generation) so UCS/A* stay optimal.
    max_stored aborts when more than that many states are in memory (memory-limit experiment)."""
    start = problem.initial_state()
    g, parent = {start: 0}, {start: None}
    tie = 0
    frontier = [(f(0, start), 0, tie, start)]
    closed, expanded = set(), 0
    while frontier:
        _, _, _, s = heapq.heappop(frontier)
        if s in closed:                                # stale duplicate entry
            continue
        if problem.is_goal(s):
            return _result("ok", _rebuild(parent, s), expanded, problem, stored=len(g))
        closed.add(s)
        expanded += 1
        if max_expanded and expanded > max_expanded:
            return _result("node_limit", None, expanded, problem, stored=len(g))
        for _, s2, c in problem.successors(s):
            g2 = g[s] + c
            if s2 not in closed and g2 < g.get(s2, INF):
                g[s2], parent[s2] = g2, s
                pr = f(g2, s2)
                if pr < INF:                           # h = inf means a proven dead end: don't store it
                    tie += 1
                    heapq.heappush(frontier, (pr, -g2, tie, s2))
        if max_stored and len(g) > max_stored:
            return _result("memory_limit", None, expanded, problem, stored=len(g))
    return _result("no_solution", None, expanded, problem)


def ucs(problem, **kw):
    """Uniform-cost search = best-first on g. Optimal for positive step costs."""
    return best_first(problem, lambda g, s: g, **kw)


def greedy(problem, h, **kw):
    """Greedy best-first = best-first on h only. Fast, but ignores cost so far, so not optimal."""
    return best_first(problem, lambda g, s: h(s), **kw)


def astar(problem, h, **kw):
    """A* = best-first on g + h. Optimal when h is admissible (and, with a closed set, consistent)."""
    return best_first(problem, lambda g, s: g + h(s), **kw)


def weighted_astar(problem, h, w=2.0, **kw):
    """f = g + w*h with w > 1: an INADMISSIBLE heuristic w*h. Expands fewer nodes but the
    solution can cost up to w times the optimum (bounded suboptimality)."""
    return best_first(problem, lambda g, s: g + w * h(s), **kw)


# ---------------------------------------------------------------- depth-limited: DLS, IDS
class _Budget(Exception):
    """Raised to unwind the recursion when the node budget is used up."""


def dls(problem, limit, max_expanded=None, cycle_check=True, _count=None):
    """Recursive depth-limited TREE search with PATH-based cycle checking.
    Memory is O(depth): only the current path is stored, never an explored set.
    Cycle rule: skip a child if the current path already holds the same (position, delivered)
    with at least as much fuel. Why fuel matters: fuel always drops, so full states never repeat
    exactly; but coming back to the same place with the same deliveries and no more fuel can
    never help, while coming back with MORE fuel (after a charging station) can."""
    count = _count if _count is not None else [0]
    on_path = {}                                        # (pos, done) -> list of fuels on the path
    path = [problem.initial_state()]

    def recurse(s, depth):
        if problem.is_goal(s):
            return True
        if depth == limit:
            return "cutoff"
        count[0] += 1
        if max_expanded and count[0] > max_expanded:
            raise _Budget
        cut = False
        for _, s2, _ in problem.successors(s):
            key = (s2[0], s2[1])
            if cycle_check and any(f >= s2[2] for f in on_path.get(key, ())):
                continue
            on_path.setdefault(key, []).append(s2[2])
            path.append(s2)
            r = recurse(s2, depth + 1)
            if r is True:
                return True
            path.pop()
            on_path[key].pop()
            cut = cut or r == "cutoff"
        return "cutoff" if cut else False

    s0 = path[0]
    on_path[(s0[0], s0[1])] = [s0[2]]
    try:
        r = recurse(s0, 0)
    except _Budget:
        return _result("node_limit", None, count[0], problem, max_depth_reached=limit, stored=limit + 1)
    if r is True:
        return _result("ok", list(path), count[0], problem, stored=limit + 1)
    return _result("cutoff" if r == "cutoff" else "no_solution", None, count[0], problem, stored=limit + 1)


def ids(problem, max_depth=200, max_expanded=None, cycle_check=True, **_):
    """Iterative deepening: DLS with limit 0, 1, 2, ... Finds the FEWEST-MOVES solution with
    DLS's tiny memory, at the price of re-expanding shallow levels every iteration.
    The node budget is shared across all iterations."""
    count = [0]
    for limit in range(max_depth + 1):
        r = dls(problem, limit, max_expanded, cycle_check, _count=count)
        if r["status"] in ("ok", "node_limit", "no_solution"):
            r["expanded"] = count[0]
            r["depth_limit"] = limit
            return r
    return _result("cutoff", None, count[0], problem, depth_limit=max_depth)


def fuel_feasible(problem):
    """Yes/no: does ANY plan exist? Search over (position, delivered) keeping only the MOST fuel
    seen for each pair. Why this is valid: more fuel never removes a move or lowers later fuel
    (dominance), so a fuel-poorer duplicate can be dropped. At most 273 x 32 labels -> milliseconds,
    versus an exhaustive A* over ~1.2 M (pos, delivered, fuel) states when the answer is 'no'."""
    s0 = problem.initial_state()
    best, q = {(s0[0], s0[1]): s0[2]}, deque([s0])
    while q:
        s = q.popleft()
        if s[2] < best[(s[0], s[1])]:
            continue                                   # a better label for this pair arrived later
        if problem.is_goal(s):
            return True
        for _, s2, _ in problem.successors(s):
            if s2[2] > best.get((s2[0], s2[1]), -1):
                best[(s2[0], s2[1])] = s2[2]
                q.append(s2)
    return False


def infeasible_reason(world):
    """None if the instance (with the current parameters) can be solved, else a clear message incl. the
    smallest fuel capacity that would work. Why: the instructor may change parameters live (e.g. a tiny
    tank); every experiment then stops with this explanation instead of a crash."""
    if fuel_feasible(DeliveryProblem(world)):
        return None
    need = next((c for c in range(world.capacity, 1001) if fuel_feasible(DeliveryProblem(world, capacity=c))), None)
    hint = f"the smallest fuel capacity that works is {need}" if need else "some stop is unreachable (check stops/start)"
    return f"No plan can deliver every parcel with these parameters (fuel capacity {world.capacity}): {hint}."


# ---------------------------------------------------------------- measuring
def measure(fn, problem, *args, **kw):
    """Run one search and record runtime and peak memory (tracemalloc).
    Why tracemalloc: it counts Python-object memory allocated during the search (frontier,
    explored set, parents), which is exactly what differs between algorithms. Runtime includes
    tracemalloc's overhead, equally for every algorithm, so comparisons stay fair."""
    tracemalloc.start()
    t0 = time.perf_counter()
    r = fn(problem, *args, **kw)
    r["runtime_s"] = time.perf_counter() - t0
    r["peak_kb"] = tracemalloc.get_traced_memory()[1] / 1024
    tracemalloc.stop()
    return r
