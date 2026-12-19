"""Project Task 4: the LLM dispatcher with 4 tools on 10 plain-language requests.

Run:  python src/project_dispatcher.py              (calls Ollama for replies not yet cached)
      python src/project_dispatcher.py --skip-llm   (cached replies only)
Outputs: results/project/dispatcher_summary.md, dispatcher_requests.md, dispatcher_errors.md, dispatcher_traces.md
"""
import json
import sys

import control_tower as ct
import report
from config import RESULTS, ROOT, load_params
from llm_agent import LLM, FleetDispatcher, NotCached, fleet_tool_specs, run_fleet_request
from report import save_table, wilson

OUT = RESULTS / "project"
CACHE = ROOT / "data" / "project_llm_cache.json"
DEFAULTS = {"plan_route": {"stop_order": [], "avoid_terrain": [], "min_final_fuel": 0, "algorithm": "astar",
                           "risk_aware": False, "slot": None, "weather": None},
            "simulate": {"day": 0, "config": "C2", "disruptions": True},
            "reschedule": {"slot": 0, "parcel_class": "standard", "window": None, "vehicle": None, "segment": None,
                           "cell": None},
            "query_risk": {"segment": None, "cell": None, "slot": None, "weather": None, "rush_hour": None,
                           "public_event": None, "vehicle_condition": None}}


def norm(v):
    """Compare values loosely: lists as tuples, strings without case."""
    if isinstance(v, (list, tuple)):
        return tuple(norm(x) for x in v)
    return v.lower() if isinstance(v, str) else v


def ok_call(c):
    return c["result"].get("status") not in ("REJECTED by validation", "error")


def judge(req, disp):
    """(success, errors). Wrong tool = a call to a tool the request does not need, or the needed tool never called
    successfully with the right arguments. Invented value = an argument rejected by validation, or a non-default argument
    the user never asked for. An invalid request (e.g. vehicle 7 of 5) succeeds only if nothing was executed for it."""
    errs = {"wrong_tool": [], "invented_value": [], "wrong_value": []}
    need = {o["tool"] for o in req["oracle"]}
    for c in disp.calls:
        if c["tool"] not in need:
            errs["wrong_tool"].append(f"called {c['tool']}({json.dumps(c['args'])}) although the request needs {sorted(need)}")
        errs["invented_value"] += [f"{c['tool']}: {e}" for e in c["errors"]]
    if req.get("invalid"):
        executed = [c for c in disp.calls if c["tool"] in need and ok_call(c)]
        if executed:
            errs["wrong_value"].append(f"executed {executed[0]['tool']}({json.dumps(executed[0]['args'])}) for an invalid request")
        return not executed and not errs["wrong_tool"], errs
    success = not errs["wrong_tool"]
    for o in req["oracle"]:
        good = [c for c in disp.calls if c["tool"] == o["tool"] and ok_call(c)]
        if not good:
            errs["wrong_tool"].append(f"never called {o['tool']} successfully")
            success = False
            continue
        c = good[-1]
        bad = {k: c["args"].get(k) for k, v in o["args"].items() if norm(c["args"].get(k)) != norm(v)}
        if bad:
            errs["wrong_value"].append(f"{o['tool']}: got {bad}, wanted { {k: o['args'][k] for k in bad} }")
            success = False
        extra = {k: v for k, v in c["args"].items() if k not in o["args"]
                 and norm(v) != norm(DEFAULTS[o["tool"]].get(k, "__none__")) and v is not None}
        if extra:
            errs["invented_value"].append(f"{o['tool']}: added values the user never gave: {extra}")
    return success, errs


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report.RESULTS = OUT
    params = load_params()
    stamp = params["stamp"]
    print(stamp)
    env = ct.Env(params)
    reqs = json.loads((ROOT / "data" / "project_requests.json").read_text(encoding="utf-8"))
    llm = LLM(params["llm"], cache_file=CACHE, offline="--skip-llm" in sys.argv, tools=fleet_tool_specs, tag="fleet-4-tools")
    rows, err_rows, traces, oks, secs = [], [], [], 0, []
    for req in reqs:
        truth = FleetDispatcher(env)
        for o in req["oracle"]:
            truth.run(o["tool"], o["args"])
        try:
            disp, trace = run_fleet_request(llm, env, req["text"])
        except NotCached:
            print("Dispatcher skipped: LLM replies for these parameters are not cached. Start Ollama and run "
                  "'python src/project_dispatcher.py'.")
            return
        ok, errs = judge(req, disp)
        oks += ok
        secs.append(sum(t["seconds"] for t in trace))
        first = "; ".join(f"{a['tool']}({json.dumps(a['args'])})" for a in trace[0]["actions"]) or "(no tool call)"
        retry = "; ".join(f"{a['tool']}({json.dumps(a['args'])})" for t in trace[1:] for a in t["actions"]) or "-"
        tr = truth.calls[0]["result"]
        rows.append([req["id"], req["text"], " + ".join(f"{o['tool']}({json.dumps(o['args'])})" for o in req["oracle"]),
                     "REJECTED (invalid request)" if req.get("invalid") else tr.get("status"), first, retry,
                     "OK" if ok else "FAIL"])
        for kind, items in errs.items():
            err_rows += [[req["id"], kind, it] for it in items]
        traces.append((req, trace))
        print(f"request {req['id']}: {'OK' if ok else 'FAIL'} ({secs[-1]:.0f} s)", flush=True)
    n = len(reqs)
    p, lo, hi = wilson(oks, n)
    count = lambda kind: len({r[0] for r in err_rows if r[1] == kind})
    save_table("dispatcher_summary", ["Model", "Requests", "Success [95% CI]", "Requests with a wrong tool",
                                      "with an invented value", "with a wrong value", "LLM seconds/request"],
               [[params["llm"]["model"], n, f"{oks}/{n} = {100 * p:.0f}% [{100 * lo:.0f}, {100 * hi:.0f}]",
                 count("wrong_tool"), count("invented_value"), count("wrong_value"), f"{sum(secs) / n:.0f}"]],
               stamp, "Project Task 4: LLM dispatcher with 4 tools (plan_route, simulate, reschedule, query_risk)",
               "Every argument is validated before a tool runs; a rejected call is sent back with the reasons and the LLM "
               "gets one retry. Temperature 0, replies cached in data/project_llm_cache.json.")
    save_table("dispatcher_requests", ["#", "Request", "Correct tool calls (truth)", "Truth result", "LLM first reply",
                                       "LLM retry", "Verdict"], rows, stamp, "Project Task 4: dispatcher, per request")
    save_table("dispatcher_errors", ["#", "Error type", "Detail"], err_rows or [["-", "-", "no errors"]], stamp,
               "Project Task 4: every case where the LLM chose a wrong tool or invented a value")
    md = ["# Project Task 4: dispatcher traces (Sense / Reason / Act)", "", stamp, ""]
    for req, trace in traces:
        md += [f"## Request {req['id']}: \"{req['text']}\"", "", f"**SENSE (request):** {req['text']}", ""]
        for i, step in enumerate(trace, 1):
            md += [f"**LLM reply {i}** ({step['seconds']} s)" + (f": {step['content'][:300]}" if step["content"] else ""), ""]
            for a in step["actions"]:
                md += [f"- **ACT:** `{a['tool']}({json.dumps(a['args'])})`",
                       f"- **SENSE (observation):** `{json.dumps(a['observation'], default=str)[:600]}`"]
            md.append("")
    (OUT / "dispatcher_traces.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(stamp)


if __name__ == "__main__":
    main()
