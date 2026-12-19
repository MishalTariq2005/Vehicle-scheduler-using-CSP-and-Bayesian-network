"""Project Task 4: the integrated daily simulation (the "control tower").

For each simulated day:
  1. a schedule: the CSP (C1, C2) or a simple greedy assignment (C0);
  2. each vehicle's trip is routed with api.plan (risk-aware costs in C2);
  3. all vehicles move turn by turn with slip and replanning; a vehicle near the rival uses our tuned Alpha-Beta;
  4. the rival (our smart chaser) hunts the nearest LOADED vehicle; an interception holds that vehicle;
  5. each trip's delay is sampled from the hidden true risk world;
  6. at every disruption the parcels not delivered yet are rescheduled, with past slots kept fixed.
Every event is logged as SENSE / REASON / ACT / RIVAL.
"""
import math
import random
from copy import copy

import numpy as np

import api
import csp
import fleet
import risk
from config import ROOT, cms_seed
from game import AgentGame, ChaserGame, Context, best_move
from simulator import choose_lair, patrol_points, slip_outcome, step_towards

CONFIGS = {"C0": "OEL planner only (greedy assignment, plain costs)", "C1": "C0 + CSP scheduling",
           "C2": "C1 + risk-aware costs"}
TURN_LIMIT = 150          # moves per slot before a trip is called off (the vehicle is towed back)


class Env:
    """Everything that stays the same over all simulated days: settings, slot length, the learned risk model, the rival
    settings and our tuned evaluation weights. Why one object: C0, C1 and C2 must run on exactly the same world."""

    def __init__(self, params=None, bn_runs=None):
        import json
        import project_risk
        self.tw, self.cpts, self.exact, self.rm, self.s, _ = project_risk.build(params, bn_runs)
        self.w = api.default_world()
        self.L = fleet.slot_length(self.s)
        g = self.w.params["game"]
        self.cfg = {**g, **g["rival_upgrade"], "agent_depth": g["agent_depth"] or self.w.params["adversary_search_depth"]}
        tuned = ROOT / "results" / "smart_chaser" / "c_tuned_weights.json"
        self.weights = json.loads(tuned.read_text(encoding="utf-8"))["weights"] if tuned.exists() else g["weights"]
        self._ctx = {}

    def ctx(self, blocked):
        """Game Context (agent + rival distance tables) for the map with these cells closed. Cached per closure."""
        if blocked not in self._ctx:
            self._ctx[blocked] = Context(api.view(None, None, blocked), self.weights, self.cfg["window_radius"],
                                         self.cfg["chaser_terrain"])
        return self._ctx[blocked]


# ================================================================ schedules
def greedy_schedule(parcels, s, min_slot=0, unavailable=()):
    """C0: each parcel (earliest window first) goes to the capable vehicle with the fewest parcels in the earliest slot of
    its window that still has room. Only capacity and capability are respected: no trip-length, depot or fuel rule.
    Why this baseline: it is what a dispatcher without a CSP would do, so C1 - C0 shows what the CSP buys."""
    load, out = {}, {}
    for p in sorted(parcels, key=lambda p: (p["window"], p["id"])):
        lo, hi = p["window"]
        slots = list(range(max(lo, min_slot), hi + 1)) or list(range(min_slot, s["horizon_slots"]))
        options = [(load.get((v["id"], t), 0), t, v["id"]) for t in slots for v in s["vehicles"]
                   if p["cls"] in v["caps"] and (v["id"], t) not in unavailable and load.get((v["id"], t), 0) < s["vehicle_capacity"]]
        if options:
            _, t, v = min(options)
            out[p["id"]] = (v, t)
            load[(v, t)] = load.get((v, t), 0) + 1
    return out, {}


def csp_schedule(parcels, s, L, blocked, now, fixed_rech, unavailable=(), budget_s=15, prev=None):
    """C1/C2: MRV + forward checking; if it fails within the budget, min-conflicts, dropping the parcels that are still
    in conflict (they are deferred, and logged). prev = ({parcel id: (v, t)}, {v: slot}) of the plan being replaced:
    every variable tries its old value first. Returns (assignment by id, recharge slots, deferred ids, solver, result)."""
    late = [p["id"] for p in parcels if p["window"][1] < now]
    model = csp.FleetCSP(parcels, s, L, blocked=blocked, fixed_rech=fixed_rech, min_slot=now, unavailable=unavailable,
                         late_ok=late)
    prefer = {**(prev[0] if prev else {}), **{("R", v): t for v, t in (prev[1] if prev else {}).items()}}
    r = csp.mrv_fc(model, max_seconds=budget_s, prefer=prefer)
    method = "MRV+FC"
    if r["status"] != "solved":
        r = csp.min_conflicts(model, max_steps=3000, restarts=2, seed=now)
        method = "min-conflicts"
    A = r["assignment"] or {}
    trips, rech = model.schedule(A) if A else ({}, {})
    deferred = []
    used = {}
    for v, t in sorted(rech.items()):                   # repair bay clashes left by min-conflicts
        if used.get(t, 0) >= s["charging_bays"] and v not in fixed_rech:
            free = [x for x in range(now, s["horizon_slots"]) if used.get(x, 0) < s["charging_bays"]
                    and (v, x) not in model.unavailable]
            if free:
                t = min(free, key=lambda x: (len(trips.get((v, x), [])), x))
                rech[v] = t
                deferred += [model.parcels[j]["id"] for j in trips.pop((v, t), [])]
        used[t] = used.get(t, 0) + 1
    for key, idx in trips.items():
        cells = [model.parcels[j]["cell"] for j in idx]
        while idx and (not model.trip_ok(cells) or rech.get(key[0]) == key[1]):
            j = idx.pop()                               # drop the last parcel of a broken trip until it is valid
            cells.pop()
            deferred.append(model.parcels[j]["id"])
    out = {model.parcels[j]["id"]: key for key, idx in trips.items() for j in idx}
    deferred += [p["id"] for i, p in enumerate(model.parcels) if i not in A]
    return out, rech, deferred, method, r


# ================================================================ one trip (vehicle, slot)
class Trip:
    """A vehicle driving depot -> its parcels -> depot in one slot."""

    def __init__(self, vid, parcels, depot, fuel):
        self.vid, self.parcels, self.left = vid, list(parcels), list(parcels)
        self.pos, self.fuel, self.time, self.cost = depot, fuel, 0.0, 0.0
        self.route, self.plan, self.trail = [depot], [], [depot]
        self.done = not parcels
        self.stranded = False
        self.slips = self.replans = self.captures = 0
        self.arrival = {}

    def onboard(self):
        return len(self.left)


def plan_trip(env, t, costs, blocked):
    """(Re)plan the rest of a trip with api.plan: remaining parcels in any order, then back to the depot."""
    cells = sorted({p["cell"] for p in t.left})
    r = api.plan(t.pos, cells, end=env.s["depot"], fuel=t.fuel, costs=costs, blocked=blocked)
    t.plan = r["route"][1:] if r["status"] == "ok" else None
    return r


def trip_game(env, t, blocked, costs):
    """A game Context for this trip: the shared map tables + this trip's own delivery problem (its parcels, then the
    depot), so our evaluation function and the rival's game search see the right stops."""
    base = env.ctx(blocked)
    g = copy(base)
    g.w = api.view(None, costs, blocked)
    g.problem = api._EndProblem(g.w, env.s["depot"], start=t.pos, stops=sorted({p["cell"] for p in t.left}), fuel=t.fuel)
    g.H = api.heuristics(g.problem, g.w, costs, blocked)
    g.plans = {}
    return g


# ================================================================ the rival
def rival_step(env, ctx, trips, c, lair, mem, swarm):
    """Our smart chaser in the fleet: target = the nearest LOADED vehicle (it hunts parcels).
    Near (<= trigger): its own Alpha-Beta (ChaserGame). In sight: cut off the target's PLANNED route (earliest cell it can
    reach no later than the vehicle), else step towards it. Out of sight: memory, then patrol. Returns (cell, mode, target).
    `swarm` > 0 (rival_swarm disruption): that many extra moves, used as a sprint the first time a vehicle is in sight."""
    loaded = [t for t in trips if t.onboard() and not t.done and not t.stranded]
    if not loaded:
        return c, "waiting", None, swarm
    tgt = min(loaded, key=lambda t: (ctx.chase_dist(t.pos, c), t.vid))
    d = ctx.chase_dist(tgt.pos, c)
    cfg = env.cfg
    options = ctx.chaser_moves(c)
    if not options:
        return c, "waiting", tgt, swarm
    if d <= cfg["trigger_distance"]:
        mem["seen"], mem["ttl"] = tgt.pos, cfg.get("memory_turns", 0)
        g = trip_game(env, tgt, mem["blocked"], None)
        child, _, _ = best_move(ChaserGame(g), (tgt.pos, c, frozenset(), tgt.fuel), env.w.params["adversary_search_depth"])
        return (child[1] if child else c), "game search", tgt, swarm
    if d <= cfg["chaser_sight"]:
        mem["seen"], mem["ttl"] = tgt.pos, cfg.get("memory_turns", 0)
        goal = next((x for k, x in enumerate(tgt.plan or [], start=1) if ctx.chase_dist(x, c) <= k), tgt.pos)
        nxt = c if goal == c else step_towards(ctx, options, goal)
        if swarm:                                         # rival_swarm: a sprint of extra moves towards the cut-off
            for _ in range(swarm):
                opts = ctx.chaser_moves(nxt)
                if not opts or nxt == goal:
                    break
                nxt = step_towards(ctx, opts, goal)
            return nxt, f"swarm sprint (+{swarm} moves)", tgt, 0
        return nxt, "intercepting", tgt, swarm
    if mem.get("ttl", 0) > 0:
        mem["ttl"] -= 1
        return step_towards(ctx, options, mem["seen"]), "searching", tgt, swarm
    pts = mem.setdefault("patrol", patrol_points(ctx, c)) or [lair]
    for _ in range(len(pts)):
        goal = pts[mem.get("pi", 0) % len(pts)]
        if goal != c and ctx.chase_dist(goal, c) < 99:
            return step_towards(ctx, options, goal), "patrolling", tgt, swarm
        mem["pi"] = mem.get("pi", 0) + 1
    return c, "waiting", tgt, swarm


# ================================================================ one slot
def run_slot(env, day, slot, trips, state, costs, rng, log, frames):
    """Move every trip of this slot turn by turn, with the rival, until all are back at the depot, stranded or out of
    turns. Updates the trips in place and the rival state in `state`."""
    w, s, cfg = env.w, env.s, env.cfg
    blocked = state["blocked"]
    ctx = env.ctx(blocked)
    view = api.view(None, None, blocked)
    for t in trips:
        if t.done:
            continue
        r = plan_trip(env, t, costs, blocked)
        if t.plan is None:
            t.stranded = True
            log(slot, 0, "REASON", f"V{t.vid}: no fuel-feasible route for {[p['id'] for p in t.left]} -> trip cancelled")
        else:
            log(slot, 0, "ACT", f"V{t.vid}: route for {len(t.left)} parcels, cost {r['base_cost']:.0f}"
                + (f" (risk-aware {r['cost']:.1f})" if costs is not None else ""))
    swarm = state["swarm"].get(slot, 0)
    for turn in range(1, TURN_LIMIT + 1):
        active = [t for t in trips if not t.done and not t.stranded]
        if not active:
            break
        for t in active:
            near = t.onboard() and ctx.chase_dist(t.pos, state["rival"]) <= cfg["trigger_distance"]
            if near:                                      # our tuned Alpha-Beta decides the move
                g = trip_game(env, t, blocked, costs)
                child, _, _ = best_move(AgentGame(g), (t.pos, state["rival"], frozenset(), t.fuel), cfg["agent_depth"])
                intended = child[0] if child else t.pos
            else:
                intended = t.plan[0] if t.plan else t.pos
            if intended == t.pos:
                continue
            nxt, slipped = intended, False
            if rng.random() < w.slip:
                nxt, slipped = slip_outcome(view, t.pos, intended, rng), True
                t.slips += 1
            t.fuel = w.capacity if nxt in w.stations else t.fuel - w.burn(t.onboard())
            if nxt != t.pos:
                t.time += w.cost[nxt[0]][nxt[1]]
                t.cost += w.cost[nxt[0]][nxt[1]]
            t.pos = nxt
            t.trail.append(nxt)
            for p in [p for p in t.left if p["cell"] == nxt]:
                t.left.remove(p)
                t.arrival[p["id"]] = t.time
                log(slot, turn, "ACT", f"V{t.vid}: delivered {p['id']} at {nxt}, time {t.time:.0f}")
            if t.fuel < 0:
                t.stranded = True
                log(slot, turn, "SENSE", f"V{t.vid}: out of fuel at {nxt}")
                continue
            if not t.left and nxt == s["depot"]:
                t.done = True
                continue
            if slipped or near or not t.plan or t.plan[0] != nxt:
                t.replans += 1
                plan_trip(env, t, costs, blocked)
                if t.plan is None:
                    t.stranded = True
                    log(slot, turn, "REASON", f"V{t.vid}: slipped to {nxt}, no fuel-feasible route left -> stranded")
                elif slipped:
                    log(slot, turn, "SENSE", f"V{t.vid}: slipped to {nxt}, replanned")
            else:
                t.plan.pop(0)
        c_old = state["rival"]
        c, mode, tgt, swarm = rival_step(env, ctx, trips, c_old, state["lair"], state["mem"], swarm)
        state["rival"] = c
        if mode != state["mode"] or mode.startswith("swarm"):
            log(slot, turn, "RIVAL", f"{mode}" + (f", target V{tgt.vid}" if tgt else "") + f" at {c}")
            state["mode"] = mode
        for t in trips:
            if t.pos == c and t.onboard() and not t.done:
                t.captures += 1
                t.time += cfg["capture_penalty"]
                state["interceptions"] += 1
                log(slot, turn, "RIVAL", f"INTERCEPTED V{t.vid} at {c} with {t.onboard()} parcels: +{cfg['capture_penalty']} "
                    "time; rival sent back to its lair")
                state["rival"], state["mem"] = state["lair"], {"blocked": blocked}
                break
        frames.append({"slot": slot, "turn": turn, "rival": state["rival"],
                       "vehicles": [(t.vid, t.pos, t.onboard(), [p["id"] for p in t.left],
                                     "stranded" if t.stranded else "done" if t.done else "go") for t in trips]})
    for t in trips:
        if not t.done and not t.stranded:
            t.stranded = True
            log(slot, TURN_LIMIT, "REASON", f"V{t.vid}: turn limit reached, towed back")


# ================================================================ one day
def simulate_day(env, day, config="C2", disruptions=True, extra_events=(), record=False):
    """One simulated day under configuration C0 / C1 / C2. Returns metrics, the event log and (if record) the frames.
    extra_events: dispatcher-made events {"slot", "type": "vehicle_breakdown"|"road_closure"|"rush_parcel", "target"}."""
    s, w, L = env.s, env.w, env.L
    rng = np.random.default_rng(cms_seed(f"ct-day-{day}"))                       # same draws for C0, C1, C2
    day_rng = random.Random(cms_seed(f"ct-world-{day}"))
    today = env.tw.sample_day(day_rng)
    weather = "rain" if today["rain"] else "clear"
    parcels = [dict(p) for p in fleet.daily_instance(s, day=day + 100)]          # days 100.. : not the Task 2 instances
    events, frames, history = [], [], []

    def log(slot, turn, tag, text):
        events.append((slot, turn, tag, text))

    disr = list(s["disruptions"]) if disruptions else []
    disr += list(extra_events)
    state = {"blocked": frozenset(), "swarm": {}, "interceptions": 0, "mode": None, "unavailable": set()}
    ctx = env.ctx(state["blocked"])
    lair = choose_lair(ctx, rng, "near_route", [p["cell"] for p in parcels])
    state.update(rival=lair, lair=lair, mem={"blocked": frozenset()})
    log(0, 0, "SENSE", f"day {day} [{config}]: {len(parcels)} parcels, weather {weather}, public event "
        f"{'ON at ' + str(env.tw.event_centre) if today['event_on'] else 'off'}, rival lair {lair}")
    assign, rech, method = schedule(env, config, parcels, 0, state, {}, log)
    history.append({"slot": 0, "reason": "start of day", "assignment": dict(assign), "recharge": dict(rech), "method": method})
    undeliverable, total_cost, trips_log = set(), 0.0, []
    for slot in range(s["horizon_slots"]):
        for ev in [e for e in disr if e["slot"] == slot]:
            reason = apply_disruption(env, ev, parcels, state, slot, day, log)
            if reason:
                if ev["type"] == "road_closure":
                    for p in parcels:
                        if "delivered" not in p and (p["cell"] in state["blocked"] or not reachable(env, p["cell"], state["blocked"])):
                            undeliverable.add(p["id"])
                            log(slot, 0, "REASON", f"{p['id']} at {p['cell']} cannot be reached after the closure: "
                                "undeliverable today")
                fixed = {v: t for v, t in rech.items() if t < slot}
                todo = [p for p in parcels if "delivered" not in p and p["id"] not in undeliverable]
                new, new_rech, method = schedule(env, config, todo, slot, state, fixed, log, (assign, rech))
                assign = {pid: vt for pid, vt in assign.items() if vt[1] < slot}
                assign.update(new)
                rech = {**fixed, **new_rech}
                history.append({"slot": slot, "reason": reason, "assignment": dict(assign), "recharge": dict(rech),
                                "method": method})
        costs = env.rm.costs(slot, weather, today["event_on"]) if config == "C2" else None
        trips = []
        for v in s["vehicles"]:
            if rech.get(v["id"]) == slot:
                log(slot, 0, "ACT", f"V{v['id']}: recharging in the depot bay")
                continue
            mine = [p for p in parcels if assign.get(p["id"]) == (v["id"], slot) and "delivered" not in p
                    and p["id"] not in undeliverable]
            if mine:
                trips.append(Trip(v["id"], mine, s["depot"], w.capacity))
        if trips:
            run_slot(env, day, slot, trips, state, costs, rng, log, frames if record else [])
        for t in trips:
            cells = t.trail or [s["depot"]]
            ev = env.tw.conditions(today, cells, slot, t.vid)
            out = env.tw.outcome(ev, day_rng)
            delayed = out["Delay"] == "yes"
            factor = s["delay_factor"] if delayed else 1.0
            total_cost += t.cost
            for p in t.parcels:
                if p["id"] in t.arrival:
                    arr = t.arrival[p["id"]] * factor
                    p["delivered"] = slot
                    p["on_time"] = p["window"][0] <= slot <= p["window"][1] and arr <= L
            trips_log.append({"slot": slot, "vid": t.vid, "parcels": [p["id"] for p in t.parcels], "cost": t.cost,
                              "time": t.time * factor, "delayed": delayed, "stranded": t.stranded, "slips": t.slips,
                              "replans": t.replans, "captures": t.captures, "trail": t.trail, "causes": ev})
            if delayed:
                log(slot, TURN_LIMIT, "SENSE", f"V{t.vid}: trip delayed ({', '.join(f'{k}={v}' for k, v in ev.items())}) "
                    f"-> time x{s['delay_factor']}")
        missed = [p for p in parcels if "delivered" not in p and p["id"] not in undeliverable and p["id"] in assign
                  and assign[p["id"]][1] == slot]
        if missed and slot + 1 < s["horizon_slots"]:
            log(slot, TURN_LIMIT, "REASON", f"{len(missed)} parcel(s) not delivered in slot {slot}: rescheduling from slot "
                f"{slot + 1}")
            fixed = {v: t for v, t in rech.items() if t <= slot}
            todo = [p for p in parcels if "delivered" not in p and p["id"] not in undeliverable]
            new, new_rech, method = schedule(env, config, todo, slot + 1, state, fixed, log, (assign, rech))
            assign = {pid: vt for pid, vt in assign.items() if vt[1] <= slot}
            assign.update(new)
            rech = {**fixed, **new_rech}
            history.append({"slot": slot + 1, "reason": "missed parcels", "assignment": dict(assign), "recharge": dict(rech),
                            "method": method})
    n = len(parcels)
    on_time = sum(bool(p.get("on_time")) for p in parcels)
    res = {"day": day, "config": config, "parcels": n, "delivered": sum("delivered" in p for p in parcels),
           "on_time": on_time, "on_time_rate": on_time / n, "route_cost": total_cost,
           "interceptions": state["interceptions"], "undeliverable": len(undeliverable),
           "stranded_trips": sum(t["stranded"] for t in trips_log), "delayed_trips": sum(t["delayed"] for t in trips_log),
           "trips": trips_log, "events": events, "history": history, "parcel_list": parcels, "weather": weather,
           "event_on": today["event_on"], "lair": state["lair"], "blocked": sorted(state["blocked"])}
    if record:
        res["frames"] = frames
    log(s["horizon_slots"] - 1, TURN_LIMIT, "SENSE", f"end of day: {on_time}/{n} on time, route cost {total_cost:.0f}, "
        f"{state['interceptions']} interceptions")
    return res


def reachable(env, cell, blocked):
    d = env.s["depot"]
    return api.cost(d, cell, blocked=blocked) < math.inf and api.cost(cell, d, blocked=blocked) < math.inf


def schedule(env, config, parcels, now, state, fixed_rech, log, prev=None):
    """The schedule for `parcels` from slot `now` on: greedy (C0) or CSP (C1, C2, keeping `prev` where it can).
    Logs what it did."""
    if config == "C0":
        a, r = greedy_schedule(parcels, env.s, now, state["unavailable"])
        log(now, 0, "REASON", f"greedy assignment of {len(a)}/{len(parcels)} parcels (capacity + capability only)")
        return a, r, "greedy"
    a, r, deferred, method, res = csp_schedule(parcels, env.s, env.L, state["blocked"], now, fixed_rech, state["unavailable"],
                                               prev=prev)
    log(now, 0, "REASON", f"CSP ({method}): {len(a)}/{len(parcels)} parcels scheduled from slot {now}, "
        f"{res['assignments']} assignments, {res['runtime_s']:.1f} s" + (f"; deferred {deferred}" if deferred else ""))
    return a, r, method


def apply_disruption(env, ev, parcels, state, slot, day, log):
    """Apply one disruption event; returns a short reason (it always triggers a reschedule)."""
    s = env.s
    kind, target = ev["type"], ev["target"]
    if kind == "rush_parcel":
        new = fleet.make_parcels(target, f"rush-{day}-{slot}", s, first_slot=slot, id_prefix=f"R{slot}-")
        parcels.extend(new)
        log(slot, 0, "SENSE", f"DISRUPTION rush_parcel: {target} new parcels {[p['id'] for p in new]}")
        return f"rush_parcel: +{target} parcels"
    if kind == "road_closure":
        seg = risk.SEGMENTS[target] if isinstance(target, int) else target
        state["blocked"] = state["blocked"] | risk.closure_cells(seg, s)
        state["mem"]["blocked"] = state["blocked"]
        log(slot, 0, "SENSE", f"DISRUPTION road_closure: segment {target} ({seg}), {len(risk.closure_cells(seg, s))} road "
            "cells closed for the rest of the day")
        return f"road_closure: segment {seg}"
    if kind == "rival_swarm":
        state["swarm"][slot] = target
        log(slot, 0, "SENSE", f"DISRUPTION rival_swarm: the rival gets {target} extra moves in slot {slot}")
        return f"rival_swarm: +{target} rival moves"
    if kind == "vehicle_breakdown":
        state["unavailable"] |= {(target, t) for t in range(slot, s["horizon_slots"])}
        log(slot, 0, "SENSE", f"DISRUPTION vehicle_breakdown: V{target} out of service from slot {slot}")
        return f"vehicle_breakdown: V{target}"
    log(slot, 0, "SENSE", f"unknown disruption {kind}: ignored")
    return None
