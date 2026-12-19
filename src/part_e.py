"""Part E: ablation study of our heuristic over 30 seeded scenarios.

Components of h_ours = [true cost to nearest stop] + [MST over undelivered stops] + [Heavy-Cargo-aware fuel check].
We remove one component at a time and compare A* on the same 30 scenarios as Part B.
Run:  python src/part_e.py  ->  results/e_ablation.md|csv|png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import RESULTS
from heuristics import Heuristics
from report import fmt_ci, mean_ci, save_table
from search import DeliveryProblem, astar, infeasible_reason, measure
from world import World, make_scenarios

VARIANTS = [("Full (nearest + MST + fuel check)", "ours"),
            ("− fuel check (no Heavy-Cargo awareness)", "ours_no_fuel"),
            ("− MST (nearest stop + fuel check)", "nearest_only"),
            ("− true costs (Manhattan×2 baseline)", "manhattan")]


def main(n=30):
    """A* with each variant on the same n scenarios; mean ± 95% CI of nodes, time, memory, and h(start)/C*."""
    w = World()
    msg = infeasible_reason(w)
    if msg:
        print(msg)
        return
    data ={lab: {"exp": [], "ms": [], "kb": [], "cost": [], "h0": []} for lab, _ in VARIANTS}
    for i, (start, stops) in enumerate(make_scenarios(w, n)):
        p = DeliveryProblem(w, start=start, stops=stops)
        H = Heuristics(p)
        measure(astar, p, H.ours)                                  # warm-up
        opt = None
        for lab, name in VARIANTS:
            h = getattr(H, name)
            r = measure(astar, p, h, max_expanded=2_000_000)
            opt = opt or r["cost"]
            d = data[lab]
            d["exp"].append(r["expanded"]); d["ms"].append(1000 * r["runtime_s"]); d["kb"].append(r["peak_kb"])
            d["cost"].append(r["cost"]); d["h0"].append(h(p.initial_state()) / opt)
        print(f"scenario {i + 1}/{n}", flush=True)
    full = mean_ci(data[VARIANTS[0][0]]["exp"])[0]
    rows = [[lab, fmt_ci(d["exp"], 0), f"{mean_ci(d['exp'])[0] / full:.2f}×", fmt_ci(d["ms"]), fmt_ci(d["kb"], 0),
             fmt_ci(d["h0"], 3), fmt_ci(d["cost"])] for lab, d in data.items()]
    save_table("e_ablation", ["Heuristic variant", "Nodes expanded", "vs full", "Runtime (ms)", "Peak mem (KB)",
                              "h(start)/C*", "Cost (all optimal)"],
               rows, w.stamp, f"Part E: ablation of our heuristic ({n} seeded scenarios, A*, mean ± 95% CI)",
               "Same scenarios as Part B (random start + 5 random stops; our stations, one-way streets, capacity 140).")
    fig, ax = plt.subplots(figsize=(8, 4))
    m = [mean_ci(d["exp"]) for d in data.values()]
    ax.barh(range(len(m)), [x[0] for x in m], xerr=[x[1] for x in m], capsize=3, color="teal")
    ax.set_yticks(range(len(m)), list(data), fontsize=8); ax.invert_yaxis(); ax.set_xscale("log")
    ax.set_xlabel("A* nodes expanded (mean ± 95% CI, log)"); ax.set_title(f"Ablation of our heuristic ({n} scenarios)")
    fig.text(0.5, -0.06, w.stamp, ha="center", fontsize=7)
    fig.savefig(RESULTS / "e_ablation.png", dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    import sys
    main(n=5 if "--quick" in sys.argv else 30)
