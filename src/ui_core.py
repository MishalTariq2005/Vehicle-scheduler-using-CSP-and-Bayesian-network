"""Shared UI back end: everything both UIs show is computed here, from our own modules.

Used by the official Streamlit UI (app.py) and the optional HTML UI (ui/server.py).
Why one module: the two UIs must never disagree, so the logic exists exactly once.
"""
import copy
import hashlib
import json
import time
from collections import deque

import yaml

from config import ROOT, load_params, members
from game import AgentGame, Context, best_move
from heuristics import Heuristics
from llm_agent import LLM, NotCached, run_request, system_prompt
from search import DeliveryProblem, astar, bfs, fuel_feasible, greedy, ids, infeasible_reason, measure, ucs, weighted_astar
from simulator import chaser_islands, heading, patrol_points, run_game
from world import TERRAIN_ORDER, World

ALGOS = ["A* (our heuristic)", "A* (Manhattan x2)", "A* (farthest x2)", "UCS", "BFS", "Greedy (our heuristic)",
         "Weighted A* (w=2)", "IDS (300k node budget)"]
RIVAL_KEYS = ("rival_type", "lair_mode", "patrol", "memory_turns", "anti_loop")
RIVAL_BASE = {"rival_type": "smart", "lair_mode": "near_route", "patrol": True, "memory_turns": 8, "anti_loop": True}
CONTEXTS = {}                    # params json -> (World, Context); all-pairs tables take ~1 s to build


def rival_preset(name, game_cfg):
    """Rival settings for 'none' | 'smart' (config.yaml game.rival_upgrade)."""
    if name == "none":
        return {**RIVAL_BASE, **game_cfg["rival_upgrade"], "rival_type": "none"}
    return {**RIVAL_BASE, **game_cfg["rival_upgrade"]}


def params_from(body):
    """Instance + config.yaml, then the UI's live edits (slip, capacity, depth, twists, rival settings, edited
    stops and stations). Why here: the same load_params() as every experiment, so a UI cannot drift from them."""
    p = copy.deepcopy(load_params())
    if "slip" in body:
        p["slip_probability"] = float(body["slip"])
    if "capacity" in body:
        p["fuel_capacity"] = int(body["capacity"])
    if "depth" in body:
        p["adversary_search_depth"] = int(body["depth"])
    if body.get("stops"):
        p["delivery_stops"] = [list(map(int, s)) for s in body["stops"]]
    if body.get("stations") is not None:
        p["charging_stations"] = [list(map(int, s)) for s in body["stations"]]
    p["twists_enabled"] = {**p["twists_enabled"], **body.get("twists", {})}
    p["game"] = {**p["game"], **{k: body[k] for k in RIVAL_KEYS if k in body}}
    return p


def context(p):
    """(World, Context) for these parameters, cached (rival settings are excluded: they only steer run_game)."""
    key = json.dumps({**p, "game": {k: v for k, v in p["game"].items() if k not in RIVAL_KEYS}}, sort_keys=True, default=list)
    if key not in CONTEXTS:
        if len(CONTEXTS) >= 6:
            CONTEXTS.pop(next(iter(CONTEXTS)))
        w = World(p)
        g = p["game"]
        CONTEXTS[key] = (w, Context(w, g["weights"], g["window_radius"], g["chaser_terrain"]))
    return CONTEXTS[key]


def cache_key(llm_cfg, world, text):
    """Same key as llm_agent.LLM.invoke for the FIRST reply of a request (= can it be replayed without Ollama?)."""
    msgs = [{"role": "system", "content": system_prompt(world)}, {"role": "human", "content": text}]
    return hashlib.sha256(json.dumps([llm_cfg["model"], msgs], sort_keys=True).encode()).hexdigest()


def instance_info():
    """Map, controls' defaults, group and the 20 benchmark requests (with 'cached' flags), from instance.json + config.yaml."""
    p = load_params()
    w = World(p)
    cache_file = ROOT / "data" / "llm_cache.json"
    cached = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    reqs = json.loads((ROOT / "data" / "requests.json").read_text(encoding="utf-8"))
    return {"instance_id": p["instance_id"], "grid": w.grid, "n": w.n, "terrain": TERRAIN_ORDER,
            "terrain_cost": p["terrain_cost"], "start": w.start, "stops": w.stops,
            "stations": sorted(tuple(s) for s in p["charging_stations"]), "one_way": p["one_way_cells"],
            "capacity": p["fuel_capacity"], "slip": p["slip_probability"], "depth": p["adversary_search_depth"],
            "twists": p["twists_enabled"], "game": p["game"], "stamp": w.stamp,
            "members": [list(m) for m in members()], "algos": ALGOS, "llm_model": p["llm"]["model"], "llm": p["llm"],
            "requests": [{"id": r["id"], "text": r["text"], "cached": cache_key(p["llm"], w, r["text"]) in cached}
                         for r in reqs]}


def run_plan(body):
    """Part B: run the chosen planner (search.measure gives nodes, runtime and peak memory)."""
    p = params_from(body)
    w, _ = context(p)
    prob = DeliveryProblem(w)
    H = Heuristics(prob)
    runners = dict(zip(ALGOS, [(astar, (H.ours,)), (astar, (H.manhattan,)), (astar, (H.farthest,)), (ucs, ()), (bfs, ()),
                               (greedy, (H.ours,)), (weighted_astar, (H.ours, 2.0)), (ids, ())]))
    fn, args = runners.get(body.get("algo"), runners[ALGOS[0]])
    r = measure(fn, prob, *args, max_expanded=300_000)
    path = r["path"] or [prob.initial_state()]
    return {"status": r["status"], "cost": r["cost"], "moves": r["moves"], "expanded": r["expanded"],
            "runtime_ms": round(1000 * r["runtime_s"], 1), "peak_kb": round(r["peak_kb"]),
            "path": [{"a": s[0], "done": sorted(s[1]), "fuel": s[2]} for s in path],
            "message": None if r["status"] == "ok" else (infeasible_reason(w) or f"stopped: {r['status']}")}


def run_game_trace(body):
    """Part C: one full run_game trace (frames + SENSE/REASON/RIVAL/ACT events) for a UI to play back."""
    p = params_from(body)
    w, ctx = context(p)
    try:
        st = run_game(ctx, int(body.get("seed", 0)) + 1000, p["game"], mode=body.get("mode", "alphabeta"), slip=w.slip)
    except ValueError as e:                     # no fuel-feasible plan with these parameters
        return {"error": str(e)}
    rival = p["game"].get("rival_type", "chaser") != "none"
    island = chaser_islands(ctx).get(st["lair"], {st["lair"]}) if rival else set()
    keys = ("outcome", "reason", "cost", "captures", "slips", "slip_replans", "evade_replans", "game_turns",
            "near_turns", "ab_nodes", "rival_moves", "plan_cost", "fuel_end", "moves", "back_and_forth",
            "loops_broken", "rival_holds")
    return {**{k: st[k] for k in keys}, "frames": st["frames"], "events": st["events"], "slip_cells": st["slip_cells"],
            "lair": st["lair"] if rival else None, "anti_loop": bool(p["game"].get("anti_loop")),
            "island": sorted(island), "patrol": patrol_points(ctx, st["lair"]) if rival and p["game"].get("patrol") else [],
            "sight": p["game"]["chaser_sight"], "trigger": p["game"]["trigger_distance"],
            "depth": p["adversary_search_depth"], "rival_type": p["game"].get("rival_type", "chaser")}


def rival_nodes(body):
    """Minimax vs Alpha-Beta (no ordering / our ordering) on one game position, depth 1..rival depth (max 8)."""
    p = params_from(body)
    w, ctx = context(p)
    f = body["frame"]
    s = (tuple(f["a"]), tuple(f["c"]), frozenset(f["done"]), f["fuel"])
    game, rows = AgentGame(ctx), []
    for d in range(1, min(int(p["adversary_search_depth"]), 8) + 1):
        t = time.perf_counter()
        m = best_move(game, s, d, "minimax")
        t_mm = time.perf_counter() - t
        a0 = best_move(game, s, d, "alphabeta", order=False)
        t = time.perf_counter()
        a1 = best_move(game, s, d, "alphabeta", order=True)
        t_ab = time.perf_counter() - t
        rows.append({"depth": d, "minimax": m[2], "ab_plain": a0[2], "ab_ordered": a1[2], "ms_mm": round(1000 * t_mm, 2),
                     "ms_ab": round(1000 * t_ab, 2), "same": m[0] == a1[0] and abs(m[1] - a1[1]) < 1e-9})
    return {"rows": rows, "distance": ctx.chase_dist(s[0], s[1])}


def run_llm(body):
    """Part D: one request through the existing Dispatcher (validation on/off). Offline = cached replies only."""
    p = params_from(body)
    w, _ = context(p)
    llm = LLM(p["llm"], offline=bool(body.get("offline")))
    try:
        disp, trace = run_request(llm, w, body.get("text", ""), bool(body.get("validate", True)))
    except SystemExit as e:                     # llm_agent's clear "Cannot reach Ollama ... start Ollama first"
        return {"error": str(e), "offline_hint": True}
    except NotCached:
        return {"error": "No cached reply for this exact text (and stops). Start Ollama, or pick one of the cached "
                         "requests with the original map.", "offline_hint": True}
    states = [{"a": s[0], "done": sorted(s[1]), "fuel": s[2]} for s in disp.last[0]] if disp.last else []
    return {"trace": trace, "calls": [{"tool": c["tool"], "errors": c["errors"], "status": c["result"].get("status")}
                                      for c in disp.calls], "route": [s["a"] for s in states], "route_states": states}


def path_frames(body, states):
    """Frames + ACT log lines for playing back a planned path (Route Planning, LLM Dispatcher). Event turn k-1 is shown
    from frame k on, like run_game's events. Cost = sum of the entered cells' terrain costs."""
    w, _ = context(params_from(body))
    n = len(w.stops)
    frames, events, cost = [], [], 0.0
    for k, s in enumerate(states):
        a = tuple(s["a"])
        if k:
            prev = states[k - 1]
            cost += w.cost[a[0]][a[1]]
            events.append((k - 1, "ACT", f"moved {heading(tuple(prev['a']), a)} to {a}" + (f" | fuel {s['fuel']}" if w.fuel_on else "")))
            if a in w.stations:
                events.append((k - 1, "ACT", f"refuelled at station {a}: fuel {s['fuel']}/{w.capacity}"))
            if len(s["done"]) > len(prev["done"]):
                events.append((k - 1, "ACT", f"delivered parcel at {a} ({len(s['done'])}/{n})"
                               + (f", burn now {w.burn(n - len(s['done']))}/move" if w.fuel_on else "")))
        frames.append({"a": a, "c": None, "fuel": s["fuel"], "done": s["done"], "cost": cost})
    return frames, events


def llm_events(text, res):
    """The LLM run as log lines (shown from the start): SENSE = request and tool observations, REASON = the model's
    reply text / thought, ACT = each tool call it made."""
    ev = [(-1, "SENSE", f"request: {text}")]
    if res.get("error"):
        return ev + [(-1, "SENSE", res["error"])]
    for k, s in enumerate(res["trace"], 1):
        ev.append((-1, "REASON", f"LLM reply {k} ({s['seconds'] or 0} s): " + ((s["thought"] or s["content"]).strip() or "(no text, tool calls only)")))
        for a in s["actions"]:
            ev.append((-1, "ACT", f"{a['tool']}({json.dumps(a['args'])})"))
            o = a["observation"]
            ev.append((-1, "SENSE", "-> " + ", ".join(f"{k_}={json.dumps(v)}" for k_, v in o.items())))
        if not s["actions"]:
            ev.append((-1, "SENSE", "no tool call in this reply"))
    return ev


# ---------------------------------------------------------------------- map editing
def _reach_from(w, src):
    """Cells reachable FROM src with legal moves (one-way streets respected)."""
    seen, q = {src}, deque([src])
    while q:
        x = q.popleft()
        for nb, _ in w.moves(x):
            if nb not in seen:
                seen.add(nb)
                q.append(nb)
    return seen


def validate_map(body):
    """Check edited stops/stations. Returns {'errors': [...], 'min_capacity': message or None}.
    Rules: inside the grid, not an obstacle, not the start, no duplicates, not both stop and station, at least one stop,
    reachable both ways from the start (one-way streets), and fuel-feasible (else: the smallest capacity that works).
    Why all of these: a bad edit must give a clear message, never a crash or a silently impossible game."""
    w0 = World(params_from({"twists": body.get("twists", {})}))
    n, start = w0.n, w0.start
    stops = [tuple(map(int, s)) for s in body.get("stops") or []]
    stations = [tuple(map(int, s)) for s in body.get("stations") or []]
    errs = [] if stops else ["at least one delivery stop is needed"]
    for kind, cells in (("stop", stops), ("station", stations)):
        for c in cells:
            if not (0 <= c[0] < n and 0 <= c[1] < n):
                errs.append(f"{kind} {list(c)} is outside the {n}x{n} grid")
            elif w0.grid[c[0]][c[1]] < 0:
                errs.append(f"{kind} {list(c)} is an obstacle")
            elif c == start:
                errs.append(f"{kind} {list(c)} is the start/depot")
        for c in {c for c in cells if cells.count(c) > 1}:
            errs.append(f"{kind} {list(c)} appears twice")
    for c in set(stops) & set(stations):
        errs.append(f"{list(c)} cannot be both a stop and a station")
    if errs:
        return {"errors": errs, "min_capacity": None}
    to_start = w0.steps_to(start)                      # cell -> start
    from_start = _reach_from(w0, start)                # start -> cell
    for kind, cells in (("stop", stops), ("station", stations)):
        for c in cells:
            if c not in from_start or c not in to_start:
                errs.append(f"{kind} {list(c)} cannot be reached both ways from the start (one-way streets / walls)")
    if errs:
        return {"errors": errs, "min_capacity": None}
    p = params_from({**body, "stops": stops, "stations": stations})
    w = World(p)
    if not fuel_feasible(DeliveryProblem(w)):
        return {"errors": [f"no fuel-feasible route with capacity {w.capacity}"], "min_capacity": infeasible_reason(w)}
    return {"errors": [], "min_capacity": None}


def overrides_yaml(stops, stations):
    """The edited map as a config.yaml `overrides:` block, so the same map can be used by every experiment."""
    return yaml.safe_dump({"overrides": {"delivery_stops": [list(map(int, s)) for s in stops],
                                         "charging_stations": [list(map(int, s)) for s in stations]}},
                          default_flow_style=None, sort_keys=False)
