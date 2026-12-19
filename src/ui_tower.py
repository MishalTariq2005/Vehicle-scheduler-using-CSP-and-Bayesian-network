"""Back end of the dashboard's Control Tower page (app.py): one simulated fleet day, the schedule table, the risk map,
segment labels and the 4-tool dispatcher. The page only draws what these functions return.
"""
import contextlib

import api
import control_tower as ct
import fleet
import risk
from config import ROOT, load_params
from llm_agent import LLM, fleet_tool_specs, run_fleet_request
from world import World

VEHICLE_COLORS = ["#2b8cbe", "#e6550d", "#31a354", "#8e6bd1", "#d6616b", "#8c6d31", "#17becf"]
CLASS_MARK = {"standard": "", "fragile": "(F)", "hazmat": "(H)", "cold_chain": "(C)"}


def make_env(ext=None):
    """The shared Env (learned risk network, settings, tuned weights). ext: project_extension values changed in the
    Tower Editor (fleet size, capacity, capabilities, ...), applied on top of instance.json + config.yaml."""
    params = load_params()
    params["project_extension"] = {**params["project_extension"], **(ext or {})}
    return ct.Env(params)


def with_world(env, params):
    """The same Env (fleet settings, learned risk network) on a World built from `params`: the sidebar's slip, fuel
    capacity, rival depth and twists. Cheap: the risk network is not relearned (the terrain does not change)."""
    import copy
    e = copy.copy(env)
    e.w = World(params)
    with active(e):
        e.L = fleet.slot_length(e.s, e.w)
    g = e.w.params["game"]
    e.cfg = {**env.cfg, "agent_depth": g["agent_depth"] or e.w.params["adversary_search_depth"]}
    e._ctx = {}
    return e


@contextlib.contextmanager
def active(env):
    """Make env.w the project's shared world while the Control Tower runs: control_tower, fleet, risk and the planner
    API all read api.default_world()."""
    # ponytail: swaps a process-wide world (fine for one viva user); thread a world argument through api if many users
    old = api._WORLD.get("w")
    api._WORLD["w"] = env.w
    try:
        yield
    finally:
        if old is None:
            api._WORLD.pop("w", None)
        else:
            api._WORLD["w"] = old


def run_day(env, day, config, disruptions):
    """One simulated day with frames recorded for playback."""
    with active(env):
        return ct.simulate_day(env, day, config, disruptions=disruptions, record=True)


def schedule_rows(env, res, version):
    """Vehicle x slot table of one schedule version (0 = start of day, then one per reschedule)."""
    h = res["history"][version]
    by_id = {p["id"]: p for p in res["parcel_list"]}
    rows = []
    for v in env.s["vehicles"]:
        row = {"Vehicle": f"V{v['id']} ({'/'.join(sorted(v['caps']))})"}
        for t in range(env.s["horizon_slots"]):
            if h["recharge"].get(v["id"]) == t:
                row[f"Slot {t}"] = "⚡ RECHARGE"
                continue
            ids = sorted(pid for pid, vt in h["assignment"].items() if vt == (v["id"], t))
            row[f"Slot {t}"] = " ".join(pid + CLASS_MARK.get(by_id[pid]["cls"], "") for pid in ids if pid in by_id)
        rows.append(row)
    return rows


def risk_grid(env, slot, weather, event_on):
    """P(delay) per cell (None on obstacles) for the overlay."""
    g = env.rm.grid(slot, weather, event_on)
    return [[None if x != x else round(float(x), 3) for x in row] for row in g]


def segment_labels(env):
    """(name, row, col) at the middle of each segment's triangle, for the map labels."""
    out = []
    for i, name in enumerate(risk.SEGMENTS):
        cells = risk._segments(env.w.n)[name]
        r = sum(c[0] for c in cells) / len(cells)
        c = sum(c[1] for c in cells) / len(cells)
        out.append((f"{i}: {name}", r, c))
    return out


def slot_frames(res, slot):
    """Frames of one slot (turn by turn positions of the vehicles and the rival)."""
    return [f for f in res.get("frames", []) if f["slot"] == slot]


def dispatch(env, llm_cfg, text, offline):
    """Send one request to the 4-tool dispatcher. Returns {'trace', 'calls'} or {'error'}."""
    llm = LLM(llm_cfg, cache_file=ROOT / "data" / "project_llm_cache.json", offline=offline, tools=fleet_tool_specs,
              tag="fleet-4-tools")
    try:
        with active(env):
            disp, trace = run_fleet_request(llm, env, text)
    except (Exception, SystemExit) as ex:                         # NotCached, Ollama down (SystemExit), ...
        return {"error": f"{type(ex).__name__}: {ex}" if str(ex) else type(ex).__name__}
    return {"trace": trace, "calls": disp.calls}
