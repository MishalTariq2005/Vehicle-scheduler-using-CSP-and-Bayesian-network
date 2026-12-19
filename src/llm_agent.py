"""Part D: LLM dispatcher (local Ollama model via langchain-ollama) with 3 tools and a validation layer.

Tools: plan_route (Part B planners), check_fuel_feasibility (fuel + Heavy Cargo + stations: our twist tool),
simulate (steps the world with slip). The Dispatcher executes tool calls; with validate=True it first checks
every argument against the instance and REJECTS bad ones (the LLM then gets one retry).
"""
import hashlib
import json

import numpy as np

from config import ROOT, cms_seed
from heuristics import Heuristics
from search import DeliveryProblem, astar, bfs, fuel_feasible, greedy, ucs
from world import DIRS, TERRAIN_ORDER

ALGOS = {"astar": astar, "ucs": ucs, "bfs": bfs, "greedy": greedy}
ARGS = {"plan_route": {"stop_order", "avoid_terrain", "min_final_fuel", "max_cost", "algorithm"},
        "check_fuel_feasibility": {"stop_order", "route", "min_final_fuel"},
        "simulate": {"steps", "seed"}}


class Dispatcher:
    """Executes tool calls for ONE request and logs them.
    Why a class: simulate() needs the last planned route; the log feeds the error analysis."""

    def __init__(self, world, validate):
        self.w = world
        self.validate = validate
        self.last = None            # (path, problem kwargs) of the most recent successful plan
        self.calls = []

    # ------------------------------------------------------------------ validation layer
    def _cell_errors(self, c, what):
        """A cell must be [row, col] integers, inside the grid, not an obstacle."""
        if not (isinstance(c, (list, tuple)) and len(c) == 2 and all(isinstance(v, int) for v in c)):
            return [f"{what} {c!r} is not a [row, col] pair of integers"]
        r, k = c
        if not (0 <= r < self.w.n and 0 <= k < self.w.n):
            return [f"{what} {c} is outside the {self.w.n}x{self.w.n} grid"]
        if self.w.grid[r][k] < 0:
            return [f"{what} {c} is an obstacle"]
        return []

    def check_args(self, name, args):
        """Return a list of problems with the LLM's arguments (empty = valid). Checks: known tool and
        argument names, valid cells, REAL delivery stops, no duplicates, known terrain/algorithm names,
        sane numbers, and for an explicit route: adjacency, obstacles and ONE-WAY legality.
        Why: a small LLM invents cells, stop numbers and argument names; executing those silently
        produces a plan that ignores the user's constraint."""
        if name not in ARGS:
            return [f"unknown tool {name!r}"]
        errs = [f"unknown argument {k!r} for {name}" for k in args if k not in ARGS[name]]
        stops = set(self.w.stops)
        seen = set()
        for c in args.get("stop_order") or []:
            e = self._cell_errors(c, "stop")
            if not e and tuple(c) not in stops:
                e = [f"{list(c)} is not a delivery stop; stops are {[list(s) for s in self.w.stops]}"]
            if not e and tuple(c) in seen:
                e = [f"stop {list(c)} appears twice"]
            seen.add(tuple(c) if not e else None)
            errs += e
        for t in args.get("avoid_terrain") or []:
            if t not in TERRAIN_ORDER:
                errs.append(f"unknown terrain {t!r}; use one of {TERRAIN_ORDER}")
        route = args.get("route") or []
        for i, c in enumerate(route):
            e = self._cell_errors(c, "route cell")
            errs += e
            if not e and i:
                a, b = tuple(route[i - 1]), tuple(c)
                legal = {nb for nb, _ in self.w.moves(a)}
                if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
                    errs.append(f"route step {list(a)}->{list(b)} is not between adjacent cells")
                elif b not in legal:
                    errs.append(f"route step {list(a)}->{list(b)} goes against a one-way street")
        if route and tuple(route[0]) != self.w.start:
            errs.append(f"route must start at the depot {list(self.w.start)}")
        f = args.get("min_final_fuel", 0)
        if not isinstance(f, (int, float)) or not 0 <= f <= self.w.capacity:
            errs.append(f"min_final_fuel {f!r} must be a number between 0 and {self.w.capacity}")
        mc = args.get("max_cost")
        if mc is not None and (not isinstance(mc, (int, float)) or mc <= 0):
            errs.append(f"max_cost {mc!r} must be a positive number")
        if args.get("algorithm", "astar") not in ALGOS:
            errs.append(f"unknown algorithm {args.get('algorithm')!r}; use one of {list(ALGOS)}")
        s = args.get("steps", 20)
        if not isinstance(s, int) or not 1 <= s <= 250:
            errs.append(f"steps {s!r} must be an integer 1..250")
        return errs

    def coerce(self, args):
        """NO-validation mode: keep only what can be used, silently drop the rest (unknown stops,
        unknown terrains, bad numbers). This is what a naive tool wrapper does, and it is exactly how
        a constraint gets ignored without anybody noticing."""
        stops = set(self.w.stops)
        out = {}
        so = [tuple(c) for c in args.get("stop_order") or []
              if isinstance(c, (list, tuple)) and len(c) == 2 and tuple(c) in stops]
        out["stop_order"] = list(dict.fromkeys(so))
        out["avoid_terrain"] = [t for t in args.get("avoid_terrain") or [] if t in TERRAIN_ORDER]
        f = args.get("min_final_fuel", 0)
        out["min_final_fuel"] = min(max(int(f), 0), self.w.capacity) if isinstance(f, (int, float)) else 0
        mc = args.get("max_cost")
        out["max_cost"] = mc if isinstance(mc, (int, float)) and mc > 0 else None
        out["algorithm"] = args.get("algorithm") if args.get("algorithm") in ALGOS else "astar"
        out["route"] = [tuple(c) for c in args.get("route") or [] if not self._cell_errors(c, "")]
        s = args.get("steps", 20)
        out["steps"] = min(max(s, 1), 250) if isinstance(s, int) else 20
        out["seed"] = args.get("seed", 0) if isinstance(args.get("seed", 0), int) else 0
        return out

    def run(self, name, args):
        """Execute one tool call (after validation if enabled) and log it. Returns the observation text."""
        args = dict(args or {})
        errors = self.check_args(name, args)
        if self.validate and errors:
            out = {"status": "REJECTED by validation", "errors": errors}
        elif name not in ARGS:
            out = {"status": "error", "errors": [f"unknown tool {name!r}"]}
        else:
            a = self.coerce(args)
            out = {"plan_route": lambda: self.plan_route(a["stop_order"], a["avoid_terrain"], a["min_final_fuel"],
                                                         a["max_cost"], a["algorithm"]),
                   "check_fuel_feasibility": lambda: self.check_fuel(a["stop_order"], a["route"], a["min_final_fuel"]),
                   "simulate": lambda: self.simulate(a["steps"], a["seed"])}[name]()
        self.calls.append({"tool": name, "args": args, "errors": errors, "result": out})
        return json.dumps(out)

    # ------------------------------------------------------------------ the tools themselves
    def avoided_cells(self, avoid_terrain):
        """Cells of the avoided terrain types, except the start and the stops (the customer must be
        reached whatever its terrain)."""
        bad = {TERRAIN_ORDER.index(t) for t in avoid_terrain}
        keep = {self.w.start, *self.w.stops}
        return {(r, c) for r in range(self.w.n) for c in range(self.w.n)
                if self.w.grid[r][c] in bad and (r, c) not in keep}

    def _problem(self, stop_order, avoid_terrain, min_final_fuel, **state):
        """DeliveryProblem with the dispatcher's constraints (avoid = soft penalty, see search.AVOID_PENALTY)."""
        return DeliveryProblem(self.w, order=stop_order, avoid=self.avoided_cells(avoid_terrain),
                               min_final_fuel=min_final_fuel, **state)

    def _summary(self, p, path, algo):
        """What the LLM (and the judge) sees about a plan."""
        order, prev = [], frozenset()
        for s in path:
            if s[1] != prev:
                order.append(list(p.stops[next(iter(s[1] - prev))]))
                prev = s[1]
        return {"status": "ok", "algorithm": algo, "cost": p.path_cost(path), "moves": len(path) - 1,
                "delivery_order": order, "final_fuel": path[-1][2], "min_fuel": min(s[2] for s in path),
                "station_visits": sum(1 for s in path[1:] if s[0] in self.w.stations),
                "avoided_cells_used": sum(1 for s in path[1:] if s[0] in p.avoid)}

    def plan_route(self, stop_order=(), avoid_terrain=(), min_final_fuel=0, max_cost=None, algorithm="astar"):
        """Tool 1: plan all deliveries with a Part B planner under the requested constraints."""
        kw = {"stop_order": list(stop_order), "avoid_terrain": list(avoid_terrain), "min_final_fuel": min_final_fuel}
        p = self._problem(**kw)
        if not fuel_feasible(p):
            return {"status": "infeasible", "reason": "no route satisfies these constraints (fuel, Heavy Cargo, one-way, terrain)"}
        fn = ALGOS[algorithm]
        r = fn(p, Heuristics(p).ours) if fn in (astar, greedy) else fn(p)
        out = self._summary(p, r["path"], algorithm)
        if max_cost is not None:
            best = r["cost"] if algorithm in ("astar", "ucs") else astar(p, Heuristics(p).ours)["cost"]
            if best > max_cost:
                return {"status": "infeasible", "reason": f"the cheapest route meeting the constraints costs {best} > {max_cost}"}
        self.last = (r["path"], kw)
        return out

    def check_fuel(self, stop_order=(), route=(), min_final_fuel=0):
        """Tool 2 (twist tool): can this stop order (or explicit route) be driven without running dry,
        given capacity, stations and Heavy Cargo burn (1 + parcels on board)?"""
        if route:
            fuel, done, low = self.w.capacity, set(), self.w.capacity
            for cell in route[1:]:
                fuel -= self.w.burn(len(self.w.stops) - len(done))
                if fuel < 0:
                    return {"feasible": False, "reason": f"runs out of fuel before {list(cell)}", "delivered": len(done)}
                fuel = self.w.capacity if cell in self.w.stations else fuel
                low = min(low, fuel)
                if cell in self.w.stop_index:
                    done.add(cell)
            return {"feasible": fuel >= min_final_fuel, "final_fuel": fuel, "min_fuel": low, "delivered": len(done),
                    "all_delivered": len(done) == len(self.w.stops)}
        p = self._problem(list(stop_order), [], min_final_fuel)
        if not fuel_feasible(p):
            return {"feasible": False, "reason": "no fuel-feasible route delivers the stops in this order"}
        s = self._summary(p, astar(p, Heuristics(p).ours)["path"], "astar")
        return {"feasible": True, "best_cost": s["cost"], "final_fuel": s["final_fuel"], "min_fuel": s["min_fuel"],
                "station_visits": s["station_visits"]}

    def simulate(self, steps=20, seed=0):
        """Tool 3: drive the last planned route for `steps` moves with slip; replan (same constraints) after
        every slip. Seeded from our CMS IDs + seed. Returns where the robot is and what happened."""
        if not self.last:
            return {"status": "error", "errors": ["no route yet: call plan_route first"]}
        path, kw = self.last
        rng = np.random.default_rng(cms_seed(f"simulate-{seed}"))
        s, cost, slips, replans = path[0], 0, 0, 0
        plan = path
        for step in range(steps):
            if len(plan) < 2:
                break
            intended = plan[1][0]
            if rng.random() < self.w.slip:
                d = next(dd for c, dd in self.w.moves(s[0]) if c == intended)
                # perpendicular = the other axis (N/S vs E/W), same slip rule as the Part C simulator
                perp = [c for c, dd in self.w.moves(s[0]) if (DIRS[dd][0] == 0) != (DIRS[d][0] == 0)]
                nxt = perp[int(rng.integers(len(perp)))] if perp else s[0]
                slips += 1
            else:
                nxt = intended
            p = self._problem(**kw, start=nxt, fuel=None, done=s[1])
            burn = self.w.burn(len(self.w.stops) - len(s[1]))
            fuel = self.w.capacity if nxt in self.w.stations else s[2] - burn
            i = p.idx.get(nxt)
            done = s[1] | {i} if i is not None and p.can_deliver(i, s[1]) else s[1]
            s, cost = (nxt, done, fuel), cost + self.w.cost[nxt[0]][nxt[1]]
            if fuel < 0:
                return {"status": "out of fuel", "step": step + 1, "position": list(nxt), "slips": slips}
            if nxt == intended:
                plan = plan[1:]
            else:
                replans += 1
                q = self._problem(**kw, start=nxt, fuel=fuel, done=done)
                plan = astar(q, Heuristics(q).ours)["path"] if fuel_feasible(q) else None
                if not plan:
                    return {"status": "stranded", "step": step + 1, "position": list(nxt), "fuel": fuel, "slips": slips}
        return {"status": "finished" if len(s[1]) == len(self.w.stops) else "running", "steps_done": step + 1,
                "position": list(s[0]), "fuel": s[2], "delivered": len(s[1]), "slips": slips, "replans": replans,
                "cost_so_far": cost}


# ---------------------------------------------------------------------- the LLM side
def system_prompt(world):
    """System prompt built from the instance (nothing hard-coded). Deliberately minimal (stops, terrains,
    'one reply'): on a CPU every prompt token costs time; the tools' own descriptions explain the rest."""
    stops = ", ".join(f"{i}=[{r},{c}]" for i, (r, c) in enumerate(world.stops, 1))
    return (f"Delivery dispatcher. Cells are [row,col]. Stops: {stops}. Terrains: {', '.join(TERRAIN_ORDER)}. "
            "Reply only with tool calls, all in one reply.")


def tool_specs():
    """LangChain tool definitions (names, argument schemas, descriptions) for bind_tools.
    The real work is done by Dispatcher; these only describe the tools to the model."""
    from langchain_core.tools import tool

    @tool
    def plan_route(stop_order: list[list[int]] = None, avoid_terrain: list[str] = None, min_final_fuel: int = 0,
                   max_cost: float = None, algorithm: str = "astar") -> str:
        """Plan a route for all stops. stop_order: stops to deliver first, in order. algorithm: astar|ucs|bfs|greedy."""
        return ""

    @tool
    def check_fuel_feasibility(stop_order: list[list[int]] = None, route: list[list[int]] = None,
                               min_final_fuel: int = 0) -> str:
        """Check if a stop order or a route of cells can be driven without running out of fuel."""
        return ""

    @tool
    def simulate(steps: int = 20, seed: int = 0) -> str:
        """Drive the last planned route for some steps (with random slips)."""
        return ""

    return [plan_route, check_fuel_feasibility, simulate]


class NotCached(Exception):
    """Offline mode (--skip-llm) asked for a reply that was never generated."""


class LLM:
    """ChatOllama with bind_tools, temperature 0, and a disk cache of every reply.
    Why the cache: on a CPU-only laptop one reply takes 1-3 minutes; the cache makes reruns
    (and run_all.py) instant and keeps results reproducible."""

    def __init__(self, cfg, cache_file=ROOT / "data" / "llm_cache.json", offline=False, tools=None, tag=None):
        self.cfg = cfg
        self.cache_file = cache_file
        self.cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
        self.offline = offline
        self.model = None
        self.tools = tools or tool_specs          # the project dispatcher passes fleet_tool_specs
        self.tag = tag                            # part of the cache key, so the two tool sets never share a reply

    def _connect(self):
        """Create the model lazily, with a clear message if Ollama is not running."""
        import urllib.request
        try:
            urllib.request.urlopen(self.cfg["base_url"] + "/api/tags", timeout=5)
        except OSError:
            raise SystemExit(f"Cannot reach Ollama at {self.cfg['base_url']}: start Ollama first "
                             f"(run 'ollama serve' or open the Ollama app), then 'ollama pull {self.cfg['model']}'.")
        from langchain_ollama import ChatOllama
        self.model = ChatOllama(model=self.cfg["model"], base_url=self.cfg["base_url"],
                                temperature=self.cfg["temperature"], reasoning=self.cfg.get("think", False),
                                keep_alive="30m", num_ctx=2048, num_predict=512).bind_tools(self.tools())

    def invoke(self, messages):
        """Return {'content', 'thinking', 'tool_calls', 'seconds'} for a message list (cached by content)."""
        import time
        key_parts = [self.cfg["model"], messages] + ([self.tag] if self.tag else [])     # OEL keys stay unchanged
        key = hashlib.sha256(json.dumps(key_parts, sort_keys=True).encode()).hexdigest()
        if key not in self.cache:
            if self.offline:
                raise NotCached("reply not cached and --skip-llm given")
            if self.model is None:
                self._connect()
            from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
            lc = []
            for m in messages:
                if m["role"] == "system":
                    lc.append(SystemMessage(m["content"]))
                elif m["role"] == "human":
                    lc.append(HumanMessage(m["content"]))
                elif m["role"] == "ai":
                    lc.append(AIMessage(m["content"], tool_calls=m["tool_calls"]))
                else:
                    lc.append(ToolMessage(m["content"], tool_call_id=m["id"]))
            t = time.time()
            r = self.model.invoke(lc)
            self.cache[key] = {"content": r.content, "thinking": r.additional_kwargs.get("reasoning_content", ""),
                               "tool_calls": [{"name": c["name"], "args": c["args"], "id": c["id"] or f"call{i}"}
                                              for i, c in enumerate(r.tool_calls)],
                               "seconds": round(time.time() - t, 1)}
            self.cache_file.parent.mkdir(exist_ok=True)
            self.cache_file.write_text(json.dumps(self.cache, indent=1), encoding="utf-8")
        return self.cache[key]


def run_request(llm, world, text, validate, explain=False):
    """Sense-Reason-Act loop for one request, at most 2 LLM replies:
    reply 1 -> execute its tool calls; if validation rejected any call, send the errors back
    and allow ONE retry reply. Returns the dispatcher (with its call log) and the trace.
    explain=True (trace runs only): the non-thinking model is asked to write one sentence of reasoning
    before its tool calls, which we record as the Thought."""
    sp = system_prompt(world) + (" Before the tool calls, write ONE short sentence explaining your plan." if explain else "")
    msgs = [{"role": "system", "content": sp}, {"role": "human", "content": text}]
    disp, trace = Dispatcher(world, validate), []
    for turn in range(2):
        reply = llm.invoke(msgs)
        step = {"thought": reply["thinking"] or reply["content"], "content": reply["content"],
                "seconds": reply["seconds"], "actions": []}
        trace.append(step)
        if not reply["tool_calls"]:
            break
        obs = []
        for c in reply["tool_calls"]:
            o = disp.run(c["name"], c["args"])
            step["actions"].append({"tool": c["name"], "args": c["args"], "observation": json.loads(o)})
            obs.append({"role": "tool", "content": o, "id": c["id"]})
        if not any(a["observation"].get("status") == "REJECTED by validation" for a in step["actions"]):
            break
        msgs += [{"role": "ai", "content": reply["content"], "tool_calls": reply["tool_calls"]}, *obs]
    return disp, trace


# ====================================================================== PROJECT: the fleet dispatcher (4 tools)
FLEET_ARGS = {
    "plan_route": {"stop_order", "avoid_terrain", "min_final_fuel", "algorithm", "risk_aware", "slot", "weather"},
    "simulate": {"day", "config", "disruptions"},
    "reschedule": {"action", "vehicle", "segment", "cell", "parcel_class", "window", "slot"},
    "query_risk": {"segment", "cell", "slot", "weather", "rush_hour", "public_event", "vehicle_condition"},
}
ACTIONS = ("add_parcel", "vehicle_breakdown", "close_segment")


class FleetDispatcher:
    """Executes the project dispatcher's 4 tools for ONE request, with EVERY argument validated first.
    plan_route (+ its fuel-feasibility result), simulate (one fleet day), reschedule (the CSP), query_risk (the network).
    A rejected call returns the reasons, so the LLM can retry once. Why validate everything: a small model invents
    vehicle numbers, segment names and cells; executing them would silently answer a different question."""

    def __init__(self, env):
        self.env, self.w, self.s = env, env.w, env.s
        self.calls = []

    # ------------------------------------------------------------------ validation
    def _int(self, v, lo, hi, what):
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            return [f"{what} {v!r} must be an integer {lo}..{hi}"]
        return []

    def _cell(self, c, what):
        if not (isinstance(c, (list, tuple)) and len(c) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in c)):
            return [f"{what} {c!r} is not a [row, col] pair of integers"]
        if not (0 <= c[0] < self.w.n and 0 <= c[1] < self.w.n):
            return [f"{what} {list(c)} is outside the {self.w.n}x{self.w.n} grid"]
        if self.w.grid[c[0]][c[1]] < 0:
            return [f"{what} {list(c)} is an obstacle"]
        return []

    def _choice(self, v, options, what):
        return [] if v in options else [f"{what} {v!r} is not valid; use one of {list(options)}"]

    def check_args(self, name, a):
        """All problems with one tool call (empty list = valid)."""
        import risk
        if name not in FLEET_ARGS:
            return [f"unknown tool {name!r}; tools are {list(FLEET_ARGS)}"]
        errs = [f"unknown argument {k!r} for {name}" for k in a if k not in FLEET_ARGS[name]]
        H, nv = self.s["horizon_slots"], len(self.s["vehicles"])
        if a.get("slot") is not None:
            errs += self._int(a["slot"], 0, H - 1, "slot")
        if a.get("weather") is not None:
            errs += self._choice(a["weather"], ("clear", "rain"), "weather")
        if a.get("segment") is not None:
            errs += self._choice(a["segment"], risk.SEGMENTS, "segment")
        if a.get("cell") is not None:
            errs += self._cell(a["cell"], "cell")
        if name == "plan_route":
            seen = set()
            for c in a.get("stop_order") or []:
                e = self._cell(c, "stop")
                if not e and tuple(c) not in self.w.stops:
                    e = [f"{list(c)} is not a delivery stop; stops are {[list(x) for x in self.w.stops]}"]
                if not e and tuple(c) in seen:
                    e = [f"stop {list(c)} appears twice"]
                seen.add(tuple(c))
                errs += e
            for t in a.get("avoid_terrain") or []:
                errs += self._choice(t, TERRAIN_ORDER, "terrain")
            errs += self._choice(a.get("algorithm", "astar"), ALGOS, "algorithm")
            errs += self._int(a.get("min_final_fuel", 0), 0, self.w.capacity, "min_final_fuel")
            if a.get("risk_aware") not in (None, True, False):
                errs.append(f"risk_aware {a['risk_aware']!r} must be true or false")
            if a.get("risk_aware") and a.get("slot") is None:
                errs.append("risk_aware needs a slot (0..%d)" % (H - 1))
        elif name == "simulate":
            errs += self._int(a.get("day", 0), 0, 99, "day")
            errs += self._choice(a.get("config", "C2"), ("C0", "C1", "C2"), "config")
            if a.get("disruptions") not in (None, True, False):
                errs.append(f"disruptions {a['disruptions']!r} must be true or false")
        elif name == "reschedule":
            act = a.get("action")
            errs += self._choice(act, ACTIONS, "action")
            if act == "vehicle_breakdown":
                errs += self._int(a.get("vehicle"), 1, nv, "vehicle")
            if act == "close_segment" and a.get("segment") is None:
                errs.append(f"close_segment needs a segment: one of {risk.SEGMENTS}")
            if act == "add_parcel":
                if a.get("cell") is None:
                    errs.append("add_parcel needs a cell [row, col]")
                elif not self._cell(a["cell"], "cell"):
                    import control_tower
                    if not control_tower.reachable(self.env, tuple(a["cell"]), frozenset()):
                        errs.append(f"cell {list(a['cell'])} cannot be reached from the depot and back")
                errs += self._choice(a.get("parcel_class", "standard"), self.s["classes"], "parcel_class")
                win = a.get("window")
                if win is not None and not (isinstance(win, (list, tuple)) and len(win) == 2 and
                                            all(isinstance(x, int) for x in win) and 0 <= win[0] <= win[1] < H):
                    errs.append(f"window {win!r} must be [first, last] slots with 0 <= first <= last <= {H - 1}")
        elif name == "query_risk":
            for k in ("rush_hour", "public_event"):
                if a.get(k) not in (None, True, False):
                    errs.append(f"{k} {a[k]!r} must be true or false")
            if a.get("vehicle_condition") is not None:
                errs += self._choice(a["vehicle_condition"], ("good", "bad"), "vehicle_condition")
            if a.get("segment") is not None and a.get("cell") is not None:
                errs.append("give a segment OR a cell, not both")
            if (a.get("segment") is not None or a.get("cell") is not None) and \
                    any(a.get(k) is not None for k in ("rush_hour", "public_event", "vehicle_condition")):
                errs.append("for a segment or a cell give only slot and weather (rush hour and the event zone come "
                            "from the map); rush_hour, public_event and vehicle_condition are for a query without a place")
        return errs

    def run(self, name, args):
        """Validate, then execute one tool call; log it. Returns the observation text for the LLM."""
        # an empty value ("" or []) means "not given": the small model fills every optional argument with one.
        # Dropping it invents nothing; a REAL value that is wrong is still rejected below.
        args = {k: v for k, v in dict(args or {}).items() if v not in ("", [], None)}
        for k in ("segment", "weather", "action", "parcel_class", "vehicle_condition"):
            if isinstance(args.get(k), str):          # "East" means "east": a case fix, never a guess
                args[k] = args[k].strip().lower()
        if isinstance(args.get("config"), str):
            args["config"] = args["config"].strip().upper()
        errors = self.check_args(name, args)
        if errors:
            out = {"status": "REJECTED by validation", "errors": errors}
        else:
            try:
                out = getattr(self, name)(**args)
            except Exception as ex:                       # a tool must never crash the dispatcher
                out = {"status": "error", "errors": [f"{type(ex).__name__}: {ex}"]}
        self.calls.append({"tool": name, "args": args, "errors": errors, "result": out})
        return json.dumps(out, default=str)

    # ------------------------------------------------------------------ the 4 tools
    def plan_route(self, stop_order=(), avoid_terrain=(), min_final_fuel=0, algorithm="astar", risk_aware=False,
                   slot=None, weather=None):
        """Tool 1: route from the depot through the instance's stops (Part B planners), optionally risk-aware for a slot.
        The result includes the fuel-feasibility check (it was a separate tool in the OEL)."""
        import api
        costs = self.env.rm.costs(slot, weather, True) if risk_aware else None
        w = api.view(None, costs, ())
        avoid = Dispatcher(self.w, True).avoided_cells(avoid_terrain)
        p = DeliveryProblem(w, order=[tuple(c) for c in stop_order], avoid=avoid, min_final_fuel=min_final_fuel)
        if not fuel_feasible(p):
            return {"status": "infeasible", "fuel": {"feasible": False},
                    "reason": "no route meets these constraints from a full tank (fuel, Heavy Cargo, one-way, terrain)"}
        fn = ALGOS[algorithm]
        r = fn(p, Heuristics(p).ours) if fn in (astar, greedy) else fn(p)
        order, prev = [], frozenset()
        for st in r["path"]:
            if st[1] != prev:
                order.append(list(p.stops[next(iter(st[1] - prev))]))
                prev = st[1]
        route = [st[0] for st in r["path"]]
        return {"status": "ok", "algorithm": algorithm, "risk_aware": bool(risk_aware), "moves": len(route) - 1,
                "cost": sum(self.w.cost[x][y] for x, y in route[1:]),
                **({"risk_aware_cost": round(r["cost"], 1)} if risk_aware else {}), "delivery_order": order,
                "fuel": {"feasible": True, "final_fuel": r["path"][-1][2], "min_fuel": min(st[2] for st in r["path"]),
                         "station_visits": sum(1 for x in route[1:] if x in self.w.stations)}}

    def simulate(self, day=0, config="C2", disruptions=True):
        """Tool 2: simulate one fleet day (CSP + routing + slip + rival + delays + disruptions)."""
        import control_tower
        r = control_tower.simulate_day(self.env, day, config, disruptions=disruptions is not False)
        return {"status": "ok", "day": day, "config": config, "parcels": r["parcels"], "on_time": r["on_time"],
                "on_time_rate": round(r["on_time_rate"], 3), "route_cost": r["route_cost"],
                "interceptions": r["interceptions"], "undeliverable": r["undeliverable"],
                "stranded_trips": r["stranded_trips"], "delayed_trips": r["delayed_trips"], "weather": r["weather"]}

    def reschedule(self, action, vehicle=None, segment=None, cell=None, parcel_class="standard", window=None, slot=0):
        """Tool 3: change today's plan and re-run the CSP from `slot` (earlier slots stay fixed).
        Base plan = the day-0 schedule from backtracking + MRV + FC (results/project/schedule_day.md)."""
        import control_tower
        import csp
        import fleet
        import risk
        s, L = self.s, self.env.L
        parcels = fleet.daily_instance(s)
        base = csp.mrv_fc(csp.FleetCSP(parcels, s, L))
        before = {parcels[i]["id"]: v for i, v in base["assignment"].items() if not isinstance(i, tuple)}
        rech = {k[1]: v for k, v in base["assignment"].items() if isinstance(k, tuple)}
        todo = [p for p in parcels if before[p["id"]][1] >= slot]
        blocked, unavailable = frozenset(), set()
        if action == "add_parcel":
            win = tuple(window) if window else (slot, min(slot + s["time_window_width_slots"] - 1, s["horizon_slots"] - 1))
            todo.append({"id": "NEW1", "cell": tuple(cell), "cls": parcel_class, "window": win})
        elif action == "vehicle_breakdown":
            unavailable = {(vehicle, t) for t in range(slot, s["horizon_slots"])}
        else:
            blocked = risk.closure_cells(segment, s)
            lost = [p["id"] for p in todo if p["cell"] in blocked or not control_tower.reachable(self.env, p["cell"], blocked)]
            todo = [p for p in todo if p["id"] not in lost]
        fixed = {v: t for v, t in rech.items() if t < slot}
        after, new_rech, deferred, method, r = control_tower.csp_schedule(todo, s, L, blocked, slot, fixed, unavailable,
                                                                          prev=(before, rech))
        moved = sorted(pid for pid, vt in after.items() if before.get(pid) not in (None, vt))
        out = {"status": "ok" if not deferred else "partial", "action": action, "from_slot": slot, "solver": method,
               "parcels_rescheduled": len(after), "moved": moved, "deferred": deferred,
               "assignments_tried": r["assignments"],
               "per_vehicle": {f"V{v['id']}": sorted(t for pid, (vv, t) in after.items() if vv == v["id"]) for v in s["vehicles"]}}
        if action == "close_segment":
            out["undeliverable_after_closure"] = lost
        if action == "add_parcel":
            out["new_parcel"] = {"cell": list(cell), "class": parcel_class, "assigned": after.get("NEW1")}
        return out

    def query_risk(self, segment=None, cell=None, slot=None, weather=None, rush_hour=None, public_event=None,
                   vehicle_condition=None):
        """Tool 4: P(delay) from the learned network: for a segment or a cell (at a slot), or for given evidence."""
        rm = self.env.rm
        if segment is not None or cell is not None:
            t = 0 if slot is None else slot
            p = rm.segment_risk(segment, t, weather, True) if segment is not None else rm.p_cell(tuple(cell), t, weather, True)
            where = {"segment": segment} if segment is not None else {"cell": list(cell)}
            return {"status": "ok", **where, "slot": t, "weather": weather or "unknown", "p_delay": round(p, 3),
                    "risky": p >= 0.4, "note": "public event assumed on; vehicle condition unknown"}
        ev = {}
        if weather is not None:
            ev["Weather"] = weather
        if rush_hour is not None:
            ev["RushHour"] = "yes" if rush_hour else "no"
        if slot is not None and rush_hour is None:
            ev["RushHour"] = "yes" if slot in rm.truth.rush_slots else "no"
        if public_event is not None:
            ev["PublicEvent"] = "yes" if public_event else "no"
        if vehicle_condition is not None:
            ev["VehicleCondition"] = vehicle_condition
        p = self.env.exact.p("Delay", "yes", ev)
        return {"status": "ok", "evidence": ev, "p_delay": round(p, 3), "risky": p >= 0.4}


def fleet_system_prompt(env):
    """Built from the instance (nothing hard-coded); short, because every prompt token costs time on a CPU."""
    import risk
    s, w = env.s, env.w
    stops = ", ".join(f"{i}=[{r},{c}]" for i, (r, c) in enumerate(w.stops, 1))
    vehicles = ", ".join(f"V{v['id']}:{'/'.join(sorted(v['caps']))}" for v in s["vehicles"])
    return (f"Fleet dispatcher for a delivery company. Cells are [row,col]. Stops: {stops}. Vehicles: {vehicles}. "
            f"Slots 0..{s['horizon_slots'] - 1}; rush hour in slots {sorted(env.tw.rush_slots)}. Road segments: "
            f"{', '.join(risk.SEGMENTS)}. Parcel classes: {', '.join(s['classes'])}. Configurations: C0, C1, C2. "
            "Reply only with tool calls, all in one reply.")


def fleet_tool_specs():
    """LangChain descriptions of the 4 project tools (FleetDispatcher does the work)."""
    from langchain_core.tools import tool

    @tool
    def plan_route(stop_order: list[list[int]] = None, avoid_terrain: list[str] = None, min_final_fuel: int = 0,
                   algorithm: str = "astar", risk_aware: bool = False, slot: int = None, weather: str = None) -> str:
        """Plan a route from the depot for all stops; reports fuel feasibility. stop_order: stops to deliver first.
        risk_aware with a slot (and optional weather clear|rain) uses delay-risk costs."""
        return ""

    @tool
    def simulate(day: int = 0, config: str = "C2", disruptions: bool = True) -> str:
        """Simulate one full fleet day. config: C0 (greedy), C1 (CSP), C2 (CSP + risk-aware routes)."""
        return ""

    @tool
    def reschedule(action: str, vehicle: int = None, segment: str = None, cell: list[int] = None,
                   parcel_class: str = "standard", window: list[int] = None, slot: int = 0) -> str:
        """Re-run the fleet schedule after a change. action: add_parcel (cell, parcel_class, window) |
        vehicle_breakdown (vehicle) | close_segment (segment). slot: first slot that may change."""
        return ""

    @tool
    def query_risk(segment: str = None, cell: list[int] = None, slot: int = None, weather: str = None,
                   rush_hour: bool = None, public_event: bool = None, vehicle_condition: str = None) -> str:
        """Probability of a delivery delay: for a road segment or a cell at a slot, or for given conditions."""
        return ""

    return [plan_route, simulate, reschedule, query_risk]


def run_fleet_request(llm, env, text):
    """Same Sense-Reason-Act loop as run_request, with the 4 fleet tools: at most 2 LLM replies; the second only if
    validation rejected a call in the first. Returns (dispatcher, trace)."""
    msgs = [{"role": "system", "content": fleet_system_prompt(env)}, {"role": "human", "content": text}]
    disp, trace = FleetDispatcher(env), []
    for _ in range(2):
        reply = llm.invoke(msgs)
        step = {"thought": reply["thinking"] or reply["content"], "content": reply["content"],
                "seconds": reply["seconds"], "actions": []}
        trace.append(step)
        if not reply["tool_calls"]:
            break
        obs = []
        for c in reply["tool_calls"]:
            o = disp.run(c["name"], c["args"])
            step["actions"].append({"tool": c["name"], "args": c["args"], "observation": json.loads(o)})
            obs.append({"role": "tool", "content": o, "id": c["id"]})
        if not any(a["observation"].get("status") == "REJECTED by validation" for a in step["actions"]):
            break
        msgs += [{"role": "ai", "content": reply["content"], "tool_calls": reply["tool_calls"]}, *obs]
    return disp, trace
