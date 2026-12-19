"""Project Task 2 experiments: the three CSP solvers on the daily and stress-test instances, plus the day schedule.

Run:  python src/project_csp.py [--quick]
  ->  results/project/csp_methods.md|csv      assignments, backtracks, runtime, solved / conflicts left, per method and instance
      results/project/csp_days.md|csv         MRV+FC vs plain backtracking vs min-conflicts over several seeded days (mean ± CI)
      results/project/schedule_day.md|csv     the day-0 schedule (vehicle x slot) from MRV+FC
"""
import csv
import sys

import csp
import fleet
import report
from config import RESULTS, load_params
from report import fmt_ci, save_table

OUT = RESULTS / "project"
CLS = {"standard": "", "fragile": "F", "hazmat": "H", "cold_chain": "C"}


def solvers(s):
    """(label, function, kwargs) for each method. Budgets come from config.yaml project:."""
    return [("Backtracking + MRV + FC", csp.mrv_fc, dict(max_assignments=s["csp_max_assignments"], max_seconds=s["csp_max_seconds"])),
            ("Plain backtracking", csp.backtracking, dict(max_assignments=s["csp_max_assignments"], max_seconds=s["csp_max_seconds"])),
            ("Min-conflicts", csp.min_conflicts, dict(max_steps=s["mc_max_steps"], restarts=s["mc_restarts"], seed=0))]


def run_methods(s, L, stamp):
    """Each method on the daily instance (day 0) and the stress test. Returns the day-0 MRV+FC result."""
    rows, keep = [], None
    for name, parcels in (("daily", fleet.daily_instance(s)), ("stress test", fleet.stress_instance(s))):
        for label, fn, kw in solvers(s):
            model = csp.FleetCSP(parcels, s, L)
            r = fn(model, **kw)
            left = r.get("conflicts", 0 if r["status"] == "solved" else "-")
            rows.append([f"{name} ({len(parcels)} parcels)", label, "yes" if r["status"] == "solved" else "no", r["status"],
                         r["assignments"], r.get("backtracks", "-"), f"{r['runtime_s']:.2f}", left,
                         len(r["violations"]) if r["violations"] is not None else "-"])
            print(f"  {name} / {label}: {r['status']}, {r['assignments']} assignments, {r['runtime_s']:.1f} s", flush=True)
            if name == "daily" and fn is csp.mrv_fc:
                keep = (model, r)
    save_table("csp_methods", ["Instance", "Method", "Solved", "Status", "Assignments tried", "Backtracks", "Runtime (s)",
                               "Conflicts left", "Violations in returned schedule"],
               rows, stamp, "Project Task 2: CSP solvers on the daily and stress-test instances",
               f"L = {L:.0f} cost units per slot, capacity {s['vehicle_capacity']}, {s['charging_bays']} charging bay(s), "
               f"{s['horizon_slots']} slots. Budget: {s['csp_max_assignments']:,} assignments or {s['csp_max_seconds']} s "
               f"(backtracking); {s['mc_max_steps']:,} steps x {s['mc_restarts']} restarts (min-conflicts). "
               "Assignments tried = values given to a variable (min-conflicts: greedy start + one per step).")
    return keep


def run_days(s, L, stamp, days):
    """The three methods on `days` seeded daily instances: mean ± 95% CI of assignments and runtime, solved count."""
    data = {label: {"a": [], "t": [], "ok": 0} for label, _, _ in solvers(s)}
    for d in range(days):
        parcels = fleet.daily_instance(s, day=d)
        for label, fn, kw in solvers(s):
            r = fn(csp.FleetCSP(parcels, s, L), **kw)
            data[label]["a"].append(r["assignments"]); data[label]["t"].append(r["runtime_s"])
            data[label]["ok"] += r["status"] == "solved"
        print(f"  day {d}: done", flush=True)
    rows = [[label, f"{v['ok']}/{days}", fmt_ci(v["a"], 0), fmt_ci(v["t"], 2)] for label, v in data.items()]
    save_table("csp_days", ["Method", "Solved", "Assignments tried", "Runtime (s)"], rows, stamp,
               f"Project Task 2: the three methods on {days} seeded daily instances (mean ± 95% CI)",
               f"Seeds 'parcels-day-k', k = 0..{days - 1}, {s['parcels_per_day']} parcels each.")


def save_schedule(model, r, s, stamp):
    """schedule_day.md / .csv: one row per vehicle, one column per slot; parcels in tour order, F = fragile,
    H = hazmat, RECHARGE = the vehicle's charging-bay slot."""
    trips, rech = model.schedule(r["assignment"])
    header = ["Vehicle (capabilities)"] + [f"Slot {t}" for t in range(s["horizon_slots"])]
    rows = []
    for v in s["vehicles"]:
        row = [f"V{v['id']} ({', '.join(sorted(v['caps']))})"]
        for t in range(s["horizon_slots"]):
            if rech.get(v["id"]) == t:
                row.append("RECHARGE")
                continue
            ps = [model.parcels[j] for j in trips.get((v["id"], t), [])]
            cost = model.tour([p["cell"] for p in ps])[0]
            row.append(" ".join(p["id"] + (f"({CLS.get(p['cls'], p['cls'][0].upper())})" if p["cls"] != "standard" else "")
                                for p in ps) + (f" [trip {cost:.0f}]" if ps else ""))
        rows.append(row)
    save_table("schedule_day", header, rows, stamp, "Project Task 2: day-0 schedule from backtracking + MRV + FC",
               "Parcels in delivery order; (F) fragile, (H) hazmat; [trip c] = depot -> parcels -> depot cost (<= L). "
               "RECHARGE = the slot the vehicle spends in the depot's charging bay.")
    with open(OUT / "schedule_day_parcels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([f"# {stamp}"])
        w.writerow(["parcel", "cell", "class", "window", "vehicle", "slot"])
        for i, p in enumerate(model.parcels):
            w.writerow([p["id"], p["cell"], p["cls"], p["window"], *r["assignment"][i]])


def main(quick=False):
    OUT.mkdir(parents=True, exist_ok=True)
    report.RESULTS = OUT
    params = load_params()
    s = fleet.settings(params)
    if quick:
        s = {**s, "csp_max_seconds": 20, "mc_max_steps": 4000, "mc_restarts": 2}
    L = fleet.slot_length(s)
    print(params["stamp"])
    print(f"slot length L = {L:.0f}; vehicles {[(v['id'], sorted(v['caps'])) for v in s['vehicles']]}", flush=True)
    model, r = run_methods(s, L, params["stamp"])
    if r["status"] == "solved":
        save_schedule(model, r, s, params["stamp"])
    run_days(s, L, params["stamp"], 3 if quick else s["days"])
    print(params["stamp"])


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
