"""Part C simulator: the real (stochastic) world with slip, the rival, fuel and replanning.

Each turn: our agent moves (A* plan when the rival is far, Alpha-Beta when it is near),
the move may SLIP, then the rival moves (its own Alpha-Beta when near, otherwise its policy).
Minimax/Alpha-Beta and A* all assume moves succeed; the simulator does not, so we replan
after every slip.

Rival switches (config.yaml -> game:), defaults = the smart chaser (the plain values are still accepted):
  rival_type   none (robot alone) | chaser (plain: chase the robot's cell) | smart (also cuts off the robot's
               predicted A* path). Our instance's rival type is always "chaser"; "smart" is the same chaser, smarter.
  lair_mode    random (plain) | near_route (lair on the road/grass island closest to our A* route)
  patrol       false (plain: wait at the lair when the robot is out of sight) | true (patrol the island)
  memory_turns 0 (plain) | N (keep heading for the robot's last seen state for N turns)
  anti_loop    false (plain) | true (repetition penalty + 3-fold loop -> detour for the agent; rival does not mirror)
"""
from collections import Counter, deque

import numpy as np

from game import AgentGame, ChaserGame, best_move
from search import DeliveryProblem, astar, fuel_feasible, infeasible_reason

PERP = {"N": ("E", "W"), "S": ("E", "W"), "E": ("N", "S"), "W": ("N", "S")}
DIR_NAME = {(-1, 0): "North", (1, 0): "South", (0, 1): "East", (0, -1): "West", (0, 0): "nowhere"}


def slip_outcome(world, a, intended, rng):
    """Where the agent really ends up when a slip happens: one of the two PERPENDICULAR legal
    moves, chosen uniformly; if neither exists it stays in place (wheels spin, fuel still burns).
    Why perpendicular: models skidding sideways; it never moves through walls or against one-way arrows."""
    d = next(dd for cell, dd in world.moves(a) if cell == intended)
    alts = [cell for cell, dd in world.moves(a) if dd in PERP[d]]
    return alts[int(rng.integers(len(alts)))] if alts else a


def chaser_islands(ctx):
    """Road/grass 'islands': groups of cells the road-vehicle rival can drive between in BOTH directions
    (one-way streets respected). Returns {cell: island set}. Why: on our map road+grass split into many
    separate islands, so a rival placed on a tiny one can never reach the robot. Both directions because a
    patrol has to come back. Cached on the Context (map-only data); uses the precomputed rival distances."""
    if not hasattr(ctx, "_islands"):
        cells = [x for x in ctx.cdist if ctx.chaser_ok(x)]
        owner = {}
        for x in cells:
            if x not in owner:
                island = {y for y in cells if x in ctx.cdist[y] and y in ctx.cdist[x]}   # x -> y and y -> x
                for y in island:
                    owner[y] = island
        ctx._islands = owner
    return ctx._islands


def route_gap(ctx, island, route):
    """Fewest rival moves from any cell of `island` to (next to) any cell of our planned route; 99 = never."""
    return min((ctx.chase_dist(r, x) for x in island for r in route), default=99)


def choose_lair(ctx, rng, mode="random", route=()):
    """Rival's home cell (seeded): a free road/grass cell at least 8 moves from our start, not a stop or station.
    Why >= 8: the rival should not catch us on turn 1; it has to hunt.
    mode 'random' (original): any such cell. mode 'near_route': a cell on the island that gets closest to our
    A* route (ties -> the larger island), so the rival can reach the robot in every game."""
    w = ctx.w
    bad = set(w.stops) | w.stations | {w.start}
    cells = sorted(c for c, d in ctx.dist_to[w.start].items() if d >= 8 and c not in bad and ctx.chaser_ok(c))
    if mode == "near_route":
        owner = chaser_islands(ctx)
        islands = {id(owner[c]): owner[c] for c in cells if c in owner}.values()
        for island in sorted(islands, key=lambda isl: (route_gap(ctx, isl, route), -len(isl), min(isl))):
            pick = [c for c in cells if c in island]
            if pick:
                cells = pick
                break
    return cells[int(rng.integers(len(cells)))]


def plan_from(ctx, a, done, fuel, reserve=0, max_extra=0):
    """A* (our heuristic) from the CURRENT state. Returns the state list, or None if no plan exists
    at all (slips burned the fuel we needed: the agent is stranded).
    Robustness: we prefer the plan that keeps the LARGEST fuel reserve (reserve, reserve-6, ..., 0),
    but only if it costs at most `max_extra` more than the plain cost-optimal plan.
    Why: a cost-optimal deterministic plan spends all its fuel slack (it runs the tank down to 7-17
    whatever the capacity), so a few slips make it infeasible. Why the cost cap: ANY reserve can be
    met by driving back to the station just left; without the cap every slip triggered that detour
    (we observed this 'replanning thrash').
    Cached per (state, settings): a plan depends only on the map and the state, never on the
    rival or the evaluation weights, so repeated games (same seeds, other weights) reuse it."""
    key = (a, done, fuel, reserve, max_extra)
    if key not in ctx.plans:
        ctx.plans[key] = _plan(ctx, a, done, fuel, reserve, max_extra)
    return ctx.plans[key]


def _plan(ctx, a, done, fuel, reserve, max_extra):
    """The uncached planning work behind plan_from()."""
    p0 = DeliveryProblem(ctx.w, start=a, fuel=fuel, done=done)
    if not fuel_feasible(p0):                          # cheap yes/no first (exhaustive A* would be slow)
        return None
    base = astar(p0, ctx.H.ours)["path"]
    base_cost = ctx.problem.path_cost(base)
    for res in range(reserve, 0, -6):
        p = DeliveryProblem(ctx.w, start=a, fuel=fuel, done=done, reserve=res)
        if fuel_feasible(p):
            path = astar(p, ctx.H.ours)["path"]
            if ctx.problem.path_cost(path) <= base_cost + max_extra:
                return path
    return base


def planned_burn(ctx, path):
    """Fuel the plan expects to burn (Heavy Cargo burn summed over its moves)."""
    n = len(ctx.problem.stops)
    return sum(ctx.w.burn(n - len(s[1])) for s in path[:-1])


def intercept_cell(ctx, robot, c, horizon=40):
    """Smart chaser's cut-off: predict the robot's path (its cost-optimal A* plan from `robot` = (cell, done, fuel)) and
    return the EARLIEST cell on it that the rival can reach no later than the robot (rival moves <= robot moves).
    None if no such cell. Why: chasing the robot's current cell always leaves the rival one step behind;
    driving to where the robot WILL be cuts it off. The rival knows the stops, so it can run the same A*."""
    path = plan_from(ctx, *robot)
    for k, s in enumerate((path or [])[1:horizon + 1], start=1):
        if ctx.chase_dist(s[0], c) <= k:
            return s[0]
    return None


def patrol_points(ctx, c):
    """Cells of the rival's island closest to each stop and charging station (where the robot must go).
    Why: a parked rival never meets the robot; one that cycles between these points guards the places
    the robot cannot avoid."""
    island = chaser_islands(ctx).get(c, {c})
    pts = []
    for t in list(ctx.w.stops) + sorted(ctx.w.stations):
        best = min(island, key=lambda x: (ctx.chase_dist(t, x), x))
        if ctx.chase_dist(t, best) < 99 and best not in pts:
            pts.append(best)
    return pts


def step_towards(ctx, options, goal):
    """The rival move that gets closest to `goal` (a cell; works for mud/ford goals via chase_dist)."""
    return min(options, key=lambda m: (ctx.chase_dist(goal, m[0]), m[1]))[0]


def chaser_step(ctx, robot, c, lair, cfg, chaser_game, depth, mem):
    """The rival's policy; returns (new cell, mode). robot = (cell, delivered, fuel).
    Near (<= trigger): its own depth-limited Alpha-Beta ('game search').
    In sight (<= chaser_sight): chaser -> one step along a shortest path to the robot ('chasing');
                                smart chaser -> towards the cut-off cell on the robot's path ('intercepting').
    Out of sight: with memory, head for the last seen state ('searching'); else patrol the island
    ('patrolling') or, original rule, drive back to the lair ('returning') and wait there ('waiting').
    `mem` holds the memory and patrol state between turns (empty dict = original behaviour)."""
    a = robot[0]
    d = ctx.chase_dist(a, c)
    if d <= cfg["trigger_distance"]:
        mem["seen"], mem["ttl"] = robot, cfg.get("memory_turns", 0)
        child, _, _ = best_move(chaser_game, (a, c, robot[1], robot[2]), depth)
        return (child[1] if child else c), "game search"
    options = ctx.chaser_moves(c)
    if not options:
        return c, "waiting"
    target, mode = None, None
    if d <= cfg["chaser_sight"]:
        mem["seen"], mem["ttl"] = robot, cfg.get("memory_turns", 0)
        target, mode = robot, "chasing"
    elif mem.get("ttl", 0) > 0:
        mem["ttl"] -= 1
        target, mode = mem["seen"], "searching"
    if target is not None:
        if cfg.get("rival_type", "chaser") == "smart":
            goal = intercept_cell(ctx, target, c)
            if goal is not None:
                return (c if goal == c else step_towards(ctx, options, goal)), "intercepting"
        if mode == "searching" and c == target[0]:
            mem["ttl"] = 0                                   # reached the last seen cell: the trail is cold
        return step_towards(ctx, options, target[0]), mode
    if cfg.get("patrol"):
        pts = mem.setdefault("patrol", patrol_points(ctx, c)) or [lair]
        for _ in range(len(pts)):                            # next point we are not on and can still reach
            goal = pts[mem.get("pi", 0) % len(pts)]
            if goal != c and ctx.chase_dist(goal, c) < 99:
                return step_towards(ctx, options, goal), "patrolling"
            mem["pi"] = mem.get("pi", 0) + 1
        return c, "waiting"
    if c == lair:
        return c, "waiting"
    return min(options, key=lambda m: (ctx.cdist[lair].get(m[0], 999), m[1]))[0], "returning"


def detour_plan(ctx, a, done, fuel, c):
    """Anti-loop escape: A* from the current state with the rival's cell and its neighbours made expensive
    (soft penalty search.AVOID_PENALTY, so a route still exists if the only way passes the rival).
    Why: after a 3-fold repetition the game search clearly cannot see past the rival (horizon effect);
    committing to a plan that goes AROUND it for a few turns breaks the back-and-forth."""
    avoid = {c} | {nb for nb, _ in ctx.w.moves(c)}
    p = DeliveryProblem(ctx.w, start=a, fuel=fuel, done=done, avoid=avoid - {a})
    return astar(p, ctx.H.ours)["path"] if fuel_feasible(p) else plan_from(ctx, a, done, fuel)


def back_and_forth(frames):
    """Longest run of turns in which the (agent, rival) positions just alternate between two states
    (position == the one 2 turns ago, != the previous one). Our measure of livelock."""
    p = [(tuple(f["a"]), tuple(f["c"]) if f["c"] else None) for f in frames]
    run = best = 0
    for i in range(2, len(p)):
        run = run + 1 if p[i] == p[i - 2] and p[i] != p[i - 1] else 0
        best = max(best, run)
    return best


def heading(a, b):
    """'North'/'South'/'East'/'West' for one move a -> b (log text only)."""
    return DIR_NAME.get((b[0] - a[0], b[1] - a[1]), "?")


def run_game(ctx, seed, cfg, mode="alphabeta", slip=None, positions=None):
    """Play one game. mode: 'alphabeta' | 'minimax' | 'plan_only' (ignore the rival).
    Returns a dict of outcome + statistics. `positions` (a list) collects game-mode root states
    so node counts can be measured on REAL positions. Both search depths come from the
    instance (adversary_search_depth) unless config.yaml sets game.agent_depth.
    Also records `events` (turn, SENSE/REASON/RIVAL/ACT, text) and `frames` (one per turn) for the UI log.
    Recording never touches the random generator, so outcomes are the same with or without it."""
    w = ctx.w
    chaser_depth = w.params["adversary_search_depth"]
    agent_depth = cfg.get("agent_depth") or chaser_depth
    rng = np.random.default_rng(seed)
    slip = w.slip if slip is None else slip
    n = len(ctx.problem.stops)
    robust = (cfg.get("fuel_reserve", 0), cfg.get("reserve_max_extra_cost", 0))
    opt = plan_from(ctx, w.start, frozenset(), w.capacity)    # deterministic optimum: the baseline for 'extra cost'
    if opt is None:
        raise ValueError(infeasible_reason(w))
    lair = choose_lair(ctx, rng, cfg.get("lair_mode", "random"), [s[0] for s in opt])   # drawn even with no rival,
    no_rival = cfg.get("rival_type", "chaser") == "none"                                  # so the slip draws stay identical
    a, c, done, fuel = w.start, (None if no_rival else lair), frozenset(), w.capacity
    anti = cfg.get("anti_loop", False) and not no_rival
    hist = deque(maxlen=cfg.get("loop_window", 12))       # anti-loop: recent (agent, rival, delivered) states (penalty)
    seen = Counter()                                      # anti-loop: visits of each near-rival state this game (loops)
    commit = 0                                            # anti-loop: turns left committed to a detour
    plan = plan_from(ctx, a, done, fuel, *robust)
    st = {"seed": seed, "lair": lair, "plan_cost": ctx.problem.path_cost(opt), "plan_burn": planned_burn(ctx, opt),
          "cost": 0.0, "moves": 0, "burned": 0, "captures": 0, "slips": 0, "slip_replans": 0, "evade_replans": 0,
          "game_turns": 0, "near_turns": 0, "ab_nodes": 0, "slip_captures": 0, "rival_moves": 0,
          "loops_broken": 0, "rival_holds": 0, "outcome": None, "reason": None, "trace": [], "events": [], "frames": [],
          "slip_cells": []}
    last_slip = -10
    agent_game, chaser_game = AgentGame(ctx), ChaserGame(ctx)
    mem, rmode, turn = {}, "waiting", -1                  # turn -1 = before the first move (log only)

    def log(tag, text):
        st["events"].append((turn, tag, text))

    def frame():
        """Snapshot for the UI (state at the start of the turn + counters so far + the current plan)."""
        st["trace"].append((a, c, fuel, len(done)))
        st["frames"].append({"a": a, "c": c, "fuel": fuel, "done": sorted(done), "cost": st["cost"],
                             "slips": st["slips"], "replans": st["slip_replans"] + st["evade_replans"],
                             "nodes": st["ab_nodes"], "captures": st["captures"], "rival": rmode,
                             "plan": [s[0] for s in plan[:80]] if plan else []})

    def capture(turn):
        """Capture rule: +penalty cost, rival sent back to its lair; the 3rd capture is a loss."""
        nonlocal c
        st["captures"] += 1
        st["cost"] += cfg["capture_penalty"]
        st["slip_captures"] += turn - last_slip <= 2       # caught within 2 turns of a slip
        log("RIVAL", f"CAPTURE #{st['captures']} at {a}: +{cfg['capture_penalty']} cost, rival sent back to lair {lair}")
        c = lair
        mem.pop("ttl", None)                               # the rival loses track of the robot after a capture
        return st["captures"] >= cfg["max_captures"]

    log("SENSE", f"start {a}, fuel {fuel}/{w.capacity}, " + ("no rival" if no_rival else f"rival lair {lair}")
        + f", optimal plan cost {st['plan_cost']:.0f}")
    for turn in range(cfg["turn_limit"]):
        frame()
        dist = 99 if no_rival else ctx.chase_dist(a, c)
        near = dist <= cfg["trigger_distance"]
        st["near_turns"] += near
        if anti:                                            # --- anti-loop: remember states, break 3-fold repetition
            hist.append((a, c, done))
            agent_game.recent, agent_game.penalty = set(hist), cfg.get("repeat_penalty", 0)
            seen[(a, c, done)] += near                      # whole game: also catches long cycles (refuel, approach, flee)
            if commit == 0 and near and seen[(a, c, done)] >= cfg.get("loop_repeats", 3):
                commit, plan = cfg.get("commit_turns", 4), detour_plan(ctx, a, done, fuel, c)
                hist.clear()
                seen.clear()
                st["loops_broken"] += 1
                log("REASON", f"loop detected ({a} with rival at {c} seen {cfg.get('loop_repeats', 3)} times), "
                              f"committing to detour for {commit} turns")
        if commit:                                          # --- committed: follow the detour, no game search
            commit -= 1
            if plan is None or plan[0] != (a, done, fuel):
                plan = detour_plan(ctx, a, done, fuel, c)
                if plan is None:
                    st["outcome"], st["reason"] = "loss", "stranded (no fuel-feasible plan)"
                    log("REASON", "no fuel-feasible plan left: stranded")
                    break
            intended = plan[1][0]
        elif mode != "plan_only" and near:                    # --- reduced game: decide by search
            s = (a, c, done, fuel)
            if positions is not None:
                positions.append(s)
            child, _, nodes = best_move(agent_game, s, agent_depth, algo=mode)
            if child is None:
                st["outcome"], st["reason"] = "loss", "out of fuel"
                break
            intended = child[0]
            st["game_turns"] += 1
            st["ab_nodes"] += nodes
            log("REASON", f"rival {dist} moves away (<= {cfg['trigger_distance']}): {mode} depth {agent_depth}, "
                          f"{nodes} nodes -> {heading(a, intended)}")
            plan = None                                     # the A* plan is stale after an evasive move
        else:                                               # --- rival far: follow the A* plan
            if plan is None or plan[0] != (a, done, fuel):
                plan = plan_from(ctx, a, done, fuel, *robust)
                st["evade_replans"] += 1
                if plan is None:
                    st["outcome"], st["reason"] = "loss", "stranded (no fuel-feasible plan)"
                    log("REASON", "no fuel-feasible plan left: stranded")
                    break
                log("REASON", f"replanning A* from {a}: cost {ctx.problem.path_cost(plan):.0f}, {len(plan) - 1} moves")
            intended = plan[1][0]

        slipped = rng.random() < slip
        actual = slip_outcome(w, a, intended, rng) if slipped else intended
        burn = w.burn(n - len(done))
        if fuel < burn:
            st["outcome"], st["reason"] = "loss", "out of fuel"
            log("SENSE", f"out of fuel at {a}")
            break
        fuel = w.capacity if actual in w.stations else fuel - burn
        st["burned"] += burn
        st["cost"] += w.cost[actual[0]][actual[1]]
        st["moves"] += 1
        prev, a = a, actual
        if slipped:
            log("SENSE", f"slip! intended {intended} -> actual {a}")
            st["slip_cells"].append((turn, intended, a))
        log("ACT", f"moved {heading(prev, a)} to {a} | fuel {fuel}")
        if a in w.stations:
            log("ACT", f"refuelled at station {a}: fuel {fuel}/{w.capacity}")
        if a in ctx.problem.idx and ctx.problem.idx[a] not in done:
            log("ACT", f"delivered parcel at {a} ({len(done) + 1}/{n}), burn now {w.burn(n - len(done) - 1)}/move")
        if a in ctx.problem.idx:
            done = done | {ctx.problem.idx[a]}
        if plan is not None:
            plan = plan[1:] if len(plan) > 1 and plan[1] == (a, done, fuel) else None
        if slipped:                                          # replan after EVERY slip
            st["slips"] += 1
            last_slip = turn
            if done != ctx.problem.all_done:
                plan = detour_plan(ctx, a, done, fuel, c) if commit else plan_from(ctx, a, done, fuel, *robust)
                st["slip_replans"] += 1
                if plan is None:
                    st["outcome"], st["reason"] = "loss", "stranded (no fuel-feasible plan)"
                    log("REASON", "replan after slip: no fuel-feasible plan left, stranded")
                    break
                log("REASON", f"replan after slip from {a}: cost {ctx.problem.path_cost(plan):.0f}")
        if a == c and capture(turn):
            st["outcome"], st["reason"] = "loss", "caught 3 times"
            break
        if done == ctx.problem.all_done:
            st["outcome"] = "win" if st["captures"] == 0 else "draw"
            break

        if no_rival:
            continue
        old_c, old_mode = c, rmode
        c, rmode = chaser_step(ctx, (a, done, fuel), c, lair, cfg, chaser_game, chaser_depth, mem)
        before = st["frames"][-2] if len(st["frames"]) > 1 else None
        if anti and before and c != old_c and c == before["c"] and a == before["a"]:
            c = old_c                                        # anti-loop: do not mirror the robot back and forth
            st["rival_holds"] += 1
            log("RIVAL", f"loop detected: holding position at {c} instead of mirroring")
        st["rival_moves"] += c != old_c
        if rmode != old_mode:
            log("RIVAL", f"mode: {old_mode} -> {rmode} (at {c})")
        elif c != old_c and rmode in ("game search", "intercepting"):
            log("RIVAL", f"{rmode}: moved to {c}" + (f" [depth {chaser_depth}]" if rmode == "game search" else ""))
        if a == c and capture(turn):
            st["outcome"], st["reason"] = "loss", "caught 3 times"
            break
    else:
        st["outcome"], st["reason"] = "loss", "turn limit"
    frame()
    log("SENSE", f"game over: {st['outcome'].upper()}" + (f" ({st['reason']})" if st["reason"] else "")
        + f", cost {st['cost']:.0f}, captures {st['captures']}")
    st["fuel_end"] = fuel
    st["extra_cost"] = st["cost"] - st["captures"] * cfg["capture_penalty"] - st["plan_cost"]
    st["extra_fuel"] = st["burned"] - st["plan_burn"]
    st["back_and_forth"] = back_and_forth(st["frames"])
    st["delivered"] = len(done)
    return st
