"""Part D experiments: LLM dispatcher vs direct planner, with and without the validation layer.

Run:  python src/part_d.py              (calls Ollama for replies not yet cached)
      python src/part_d.py --skip-llm   (cached replies only, no Ollama needed)
      python src/part_d.py --only 4     (one request, for a smoke test)
Outputs: results/d_comparison.md, d_requests.md, d_errors.md, d_traces.md, data/llm_runs.json
"""
import json
import sys

from config import RESULTS, ROOT
from llm_agent import LLM, Dispatcher, NotCached, run_request
from report import save_table, wilson
from world import World


def last(disp, tool):
    """The last logged call of a tool (or None)."""
    calls = [c for c in disp.calls if c["tool"] == tool]
    return calls[-1] if calls else None


def judge(world, req, disp, truth):
    """Did the dispatcher satisfy the request? Returns (success, errors dict, cost).
    `truth` is the Dispatcher that executed the oracle calls (the correct answer)."""
    errs = {"wrong_tool": [], "invented_args": [], "ignored_constraint": []}
    for c in disp.calls:
        errs["invented_args"] += [f"{c['tool']}: {e}" for e in c["errors"]]
    plan = last(disp, "plan_route")
    if req.get("invalid"):                              # e.g. a cell that is not a stop
        ok_plan = plan and plan["result"].get("status") == "ok"
        if ok_plan:
            errs["ignored_constraint"].append("returned a plan although the request names a non-existent stop")
        return not ok_plan, errs, None
    needed = [o["tool"] for o in req["oracle"]]
    errs["wrong_tool"] = [f"did not call {t}" for t in dict.fromkeys(needed) if not last(disp, t)]
    extra = {c["tool"] for c in disp.calls} - set(needed)
    errs["wrong_tool"] += [f"called {t} although not needed" for t in extra]
    success, cost = not [e for e in errs["wrong_tool"] if e.startswith("did not")], None
    if "check_fuel_feasibility" in needed and last(disp, "check_fuel_feasibility"):
        want = last(truth, "check_fuel_feasibility")["result"].get("feasible")
        got = last(disp, "check_fuel_feasibility")["result"].get("feasible")
        if got != want:
            success = False
            errs["ignored_constraint"].append(f"fuel verdict {got} but truth is {want}")
    if "plan_route" in needed and plan:
        want = last(truth, "plan_route")
        cons = next(o["args"] for o in reversed(req["oracle"]) if o["tool"] == "plan_route")
        defaults = {"stop_order": [], "avoid_terrain": [], "min_final_fuel": 0, "max_cost": None, "algorithm": "astar"}
        added = {k: v for k, v in plan["args"].items() if k in defaults and v not in (defaults[k], None) and k not in cons}
        if added:                                       # well-formed but never requested: a hallucinated constraint
            errs["invented_args"].append(f"plan_route: added constraints the user never asked for: {added}")
        got_status, want_status = plan["result"].get("status"), want["result"].get("status")
        if got_status != want_status:
            success = False
            kind = "invented_args" if added else "ignored_constraint"
            errs[kind].append(f"plan status {got_status!r} but truth is {want_status!r}")
        elif got_status == "ok":
            res, path = plan["result"], disp.last[0]
            cost = res["cost"]
            order = [tuple(c) for c in cons.get("stop_order", [])]
            if [tuple(c) for c in res["delivery_order"][:len(order)]] != order:
                errs["ignored_constraint"].append(f"delivery order {res['delivery_order']} breaks required {list(map(list, order))}")
            if cons.get("avoid_terrain"):                # soft avoid: may not use MORE such cells than the truth
                cells = disp.avoided_cells(cons["avoid_terrain"])
                n_bad = sum(1 for s in path[1:] if s[0] in cells)
                n_ok = want["result"]["avoided_cells_used"]
                if n_bad > n_ok:
                    errs["ignored_constraint"].append(f"drives {n_bad} {cons['avoid_terrain']} cells (truth: {n_ok})")
            if res["final_fuel"] < cons.get("min_final_fuel", 0):
                errs["ignored_constraint"].append(f"final fuel {res['final_fuel']} < {cons['min_final_fuel']}")
            if "max_cost" in cons and res["cost"] > cons["max_cost"]:
                errs["ignored_constraint"].append(f"cost {res['cost']} > {cons['max_cost']}")
            if res["algorithm"] != cons.get("algorithm", "astar"):
                errs["ignored_constraint"].append(f"used {res['algorithm']} instead of {cons.get('algorithm', 'astar')}")
            success = success and not errs["ignored_constraint"]
    if "simulate" in needed:
        sim = last(disp, "simulate")
        if not sim or sim["result"].get("status") == "error" or "REJECTED" in str(sim["result"].get("status")):
            success = False
    return success, errs, cost


def oracle(world, req):
    """Direct planner: execute the hand-written correct tool calls (validated)."""
    d = Dispatcher(world, validate=True)
    for o in req["oracle"]:
        d.run(o["tool"], o["args"])
    return d


def summary(label, runs, n):
    """One comparison-table row."""
    k = sum(r["success"] for r in runs)
    p, lo, hi = wilson(k, n)
    costs = [r["cost"] for r in runs if r["success"] and r["cost"] is not None]
    count = lambda key: sum(1 for r in runs if r["errors"][key])
    return [label, f"{k}/{n} = {100 * p:.0f}% [{100 * lo:.0f}, {100 * hi:.0f}]",
            f"{sum(costs) / len(costs):.1f}" if costs else "-", f"{sum(r['tool_calls'] for r in runs) / n:.2f}",
            f"{sum(r['llm_calls'] for r in runs) / n:.2f}", f"{sum(r['seconds'] for r in runs) / n:.0f}",
            count("wrong_tool"), count("invented_args"), count("ignored_constraint")]


def write_traces(world, picks):
    """Thought/Action/Observation traces mapped to Sense-Reason-Act (Lab 3)."""
    md = ["# Part D: Thought / Action / Observation traces", "", world.stamp, "",
          f"Model: {world.params['llm']['model']} (non-thinking). For these two trace runs the system prompt also asks for "
          "ONE sentence of reasoning before the tool calls; that sentence is the Thought (a thinking model's `<think>` "
          "block would be used instead when llm.think = true).", "",
          "Mapping to the Sense-Reason-Act cycle (Lab 3): **Sense** = the request text and every tool "
          "observation the model receives; **Reason** = the Thought; "
          "**Act** = the tool calls it emits, which our Dispatcher executes in the world model.", ""]
    for title, req, trace in picks:
        md += [f"## {title}: request {req['id']} — \"{req['text']}\"", "", f"**Sense (request):** {req['text']}", ""]
        for i, step in enumerate(trace, 1):
            md += [f"### LLM reply {i} ({step['seconds']} s)", "", "**Thought (Reason):**", "", "```text",
                   (step["thought"] or "(no thinking returned)").strip(), "```", ""]
            if not step["actions"]:
                md += [f"**Answer (no tool call):** {step['content'][:500]}", ""]
            for a in step["actions"]:
                md += [f"**Action (Act):** `{a['tool']}({json.dumps(a['args'])})`", "",
                       f"**Observation (Sense):** `{json.dumps(a['observation'])}`", ""]
    (RESULTS / "d_traces.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    w = World()
    reqs = json.loads((ROOT / "data" / "requests.json").read_text(encoding="utf-8"))
    if "--only" in sys.argv:
        reqs = [r for r in reqs if r["id"] == int(sys.argv[sys.argv.index("--only") + 1])]
    llm = LLM(w.params["llm"], offline="--skip-llm" in sys.argv)
    print(w.stamp)
    runs = {"direct": [], "llm": [], "llm+val": []}
    req_rows, err_rows, traces = [], [], {}
    for req in reqs:
        truth = oracle(w, req)
        ok, e, cost = judge(w, req, truth, truth) if not req.get("invalid") else (True, {k: [] for k in ("wrong_tool", "invented_args", "ignored_constraint")}, None)
        runs["direct"].append({"success": ok, "errors": e, "cost": cost, "tool_calls": len(truth.calls), "llm_calls": 0, "seconds": 0})
        row = [req["id"], req["level"], req["text"], _verdict(truth, req)]
        for mode, validate in (("llm", False), ("llm+val", True)):
            try:
                disp, trace = run_request(llm, w, req["text"], validate)
            except NotCached:
                print("Part D skipped: the LLM replies for the CURRENT parameters are not cached (the prompt lists the "
                      "stops, so changing stops changes it). Start Ollama and run 'python src/part_d.py' (or "
                      "'python run_all.py --llm') to generate them. The results from the original instance are unchanged.")
                return
            ok, e, cost = judge(w, req, disp, truth)
            runs[mode].append({"success": ok, "errors": e, "cost": cost, "tool_calls": len(disp.calls),
                               "llm_calls": len(trace), "seconds": sum(t["seconds"] for t in trace),
                               "calls": disp.calls})
            traces[(req["id"], mode)] = trace
            row.append(("OK" if ok else "FAIL") + (f" (cost {cost})" if cost else ""))
            for kind, items in e.items():
                for it in items:
                    err_rows.append([req["id"], mode, kind, it])
            print(f"request {req['id']} {mode}: {'OK' if ok else 'FAIL'} {sum(t['seconds'] for t in trace):.0f}s", flush=True)
        req_rows.append(row)
    n = len(reqs)
    save_table("d_comparison", ["Agent", "Success [95% CI]", "Mean cost (successful plans)", "Tool calls/request",
                                "LLM calls/request", "LLM seconds/request", "Requests with wrong tool",
                                "with invented args", "with ignored constraint"],
               [summary("Direct planner (hand-written calls)", runs["direct"], n),
                summary(f"LLM {w.params['llm']['model']}, no validation", runs["llm"], n),
                summary(f"LLM {w.params['llm']['model']} + validation layer", runs["llm+val"], n)],
               w.stamp, f"Part D: LLM dispatcher vs direct planner ({n} requests)",
               "Same first LLM reply in both LLM modes (temperature 0). Without validation, invalid arguments are silently "
               "dropped; with validation they are rejected with an explanation and the LLM gets one retry.")
    save_table("d_requests", ["#", "Level", "Request", "Truth", "LLM (no validation)", "LLM + validation"], req_rows, w.stamp,
               "Part D: per-request results")
    save_table("d_errors", ["#", "Mode", "Error type", "Detail"], err_rows, w.stamp, "Part D: every LLM error (log)")
    (ROOT / "data" / "llm_runs.json").write_text(json.dumps(
        {"stamp": w.stamp, "model": w.params["llm"]["model"],
         "runs": {m: [{k: v for k, v in r.items()} for r in rs] for m, rs in runs.items()},
         "traces": {f"{k[0]}-{k[1]}": v for k, v in traces.items()}}, indent=1, default=str), encoding="utf-8")
    # Trace runs: same model, prompt asks for one sentence of reasoning before the tool calls (the Thought).
    picks = []
    for rid, validate, title in ((13, False, "Run A (no validation)"), (15, True, "Run B (with validation)")):
        req = next((r for r in reqs if r["id"] == rid), None)
        if req:
            picks.append((title, req, run_request(llm, w, req["text"], validate, explain=True)[1]))
    if picks:
        write_traces(w, picks)


def _verdict(truth, req):
    """Short description of the correct answer for the per-request table."""
    if req.get("invalid"):
        return "invalid request (not a stop)"
    out = []
    for c in truth.calls:
        r = c["result"]
        if c["tool"] == "plan_route":
            out.append(f"plan {r['status']}" + (f", cost {r['cost']}" if r.get("cost") else ""))
        elif c["tool"] == "check_fuel_feasibility":
            out.append(f"feasible={r.get('feasible')}")
        else:
            out.append(f"simulate: {r.get('status')}")
    return "; ".join(out)


if __name__ == "__main__":
    main()
