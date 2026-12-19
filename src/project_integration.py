"""Project Task 4 experiments: C0 / C1 / C2 over seeded simulated days, with and without the disruptions.

Run:  python src/project_integration.py [--quick]
  ->  results/project/configs.md|csv|png               mean ± 95% CI per configuration (with the instance's disruptions)
      results/project/configs_no_disruption.md|csv     the same days without disruptions
      results/project/configs_days.csv                 one row per (configuration, day)
      results/project/day_log.md                       the full SENSE / REASON / ACT / RIVAL log of day 0 under C2
      results/project/disruption_timeline.md           what each disruption changed in the day-0 C2 schedule
"""
import csv
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import control_tower as ct
import report
from config import RESULTS, load_params
from report import fmt_ci, mean_ci, save_table

OUT = RESULTS / "project"
METRICS = [("on_time_rate", "On-time delivery rate", 3), ("route_cost", "Total route cost", 0),
           ("interceptions", "Rival interceptions", 2)]
EXTRA = [("delivered", "Delivered", 1), ("undeliverable", "Undeliverable (closure)", 1), ("stranded_trips", "Stranded trips", 1),
         ("delayed_trips", "Delayed trips", 1)]


def run(env, days, disruptions):
    """{config: [day results]} for the same seeded days."""
    out = {}
    for cfg in ct.CONFIGS:
        out[cfg] = []
        for d in range(days):
            r = ct.simulate_day(env, d, cfg, disruptions=disruptions)
            out[cfg].append(r)
            print(f"  {cfg} day {d}: {r['on_time']}/{r['parcels']} on time, cost {r['route_cost']:.0f}, "
                  f"{r['interceptions']} interceptions", flush=True)
    return out


def table(res, name, stamp, title, notes):
    rows = [[f"{cfg}: {ct.CONFIGS[cfg]}", len(rs)] + [fmt_ci([r[k] for r in rs], dg) for k, _, dg in METRICS + EXTRA]
            for cfg, rs in res.items()]
    save_table(name, ["Configuration", "Days"] + [lab for _, lab, _ in METRICS + EXTRA], rows, stamp, title, notes)


def chart(res, stamp):
    """configs.png: one bar group per metric, mean with 95% CI error bars."""
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    colors = ["#566372", "#0a7490", "#f2a52e"]
    for ax, (k, lab, _) in zip(axes, METRICS):
        m = [mean_ci([r[k] for r in rs]) for rs in res.values()]
        ax.bar(list(res), [x[0] for x in m], yerr=[x[1] for x in m], capsize=5, color=colors)
        ax.set_title(lab, fontsize=11)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle(f"C0 vs C1 vs C2 over {len(next(iter(res.values())))} seeded days (mean ± 95% CI), with disruptions")
    fig.text(0.5, -0.02, stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "configs.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def per_day_csv(res, stamp):
    with open(OUT / "configs_days.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([f"# {stamp}"])
        keys = ["parcels", "delivered", "on_time", "on_time_rate", "route_cost", "interceptions", "undeliverable",
                "stranded_trips", "delayed_trips", "weather", "event_on"]
        w.writerow(["config", "day"] + keys)
        for cfg, rs in res.items():
            for r in rs:
                w.writerow([cfg, r["day"]] + [r[k] for k in keys])


def day_log(r, stamp):
    """day_log.md: every event of one day, and disruption_timeline.md: the schedule changes."""
    lines = [f"# Control tower log: day {r['day']}, {r['config']}", "", stamp, "",
             f"Weather {r['weather']}, public event {'on' if r['event_on'] else 'off'}, rival lair {r['lair']}. "
             f"Result: {r['on_time']}/{r['parcels']} on time, route cost {r['route_cost']:.0f}, "
             f"{r['interceptions']} interceptions.", "", "| Slot | Turn | Tag | Event |", "|---|---|---|---|"]
    lines += [f"| {s} | {t} | {tag} | {txt} |" for s, t, tag, txt in r["events"]]
    (OUT / "day_log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rows, prev = [], {}
    for h in r["history"]:
        moved = sorted(pid for pid, vt in h["assignment"].items() if prev.get(pid) not in (None, vt))
        added = sorted(pid for pid in h["assignment"] if pid not in prev)
        rows.append([h["slot"], h["reason"], h["method"], len(h["assignment"]), ", ".join(added[:12]) or "-",
                     ", ".join(moved[:12]) or "-", ", ".join(f"V{v}:{t}" for v, t in sorted(h["recharge"].items())) or "-"])
        prev = h["assignment"]
    save_table("disruption_timeline", ["From slot", "Why", "Solver", "Parcels scheduled", "Newly scheduled", "Moved",
                                       "Recharge slots"], rows, stamp,
               f"Project Task 4: schedule changes during day {r['day']} ({r['config']})",
               "Past slots are never changed; 'Moved' = parcels whose (vehicle, slot) changed (first 12 shown).")


def main(quick=False):
    OUT.mkdir(parents=True, exist_ok=True)
    report.RESULTS = OUT
    params = load_params()
    stamp = params["stamp"]
    print(stamp)
    env = ct.Env(params)
    days = 3 if quick else env.s["days"]
    res = run(env, days, True)
    table(res, "configs", stamp, f"Project Task 4: C0 / C1 / C2 over {days} seeded days, with the disruptions (mean ± 95% CI)",
          "Disruptions: " + ", ".join(f"slot {d['slot']} {d['type']} ({d['target']})" for d in env.s["disruptions"])
          + ". On-time = delivered inside its window and within the slot length L after any delay. Days use seeds "
          "'ct-day-k' / 'ct-world-k' and parcels 'parcels-day-(100+k)'; the same days for every configuration.")
    chart(res, stamp)
    per_day_csv(res, stamp)
    day_log(next(r for r in res["C2"] if r["day"] == 0), stamp)
    calm = run(env, days, False)
    table(calm, "configs_no_disruption", stamp,
          f"Project Task 4: C0 / C1 / C2 over the same {days} days WITHOUT disruptions (mean ± 95% CI)",
          "Same seeds as configs.md; no rush parcels, no road closure, no rival swarm.")
    print(stamp)


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
