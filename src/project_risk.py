"""Project Task 3 experiments: learn the network, exact queries, rejection sampling, risk map, route change.

Run:  python src/project_risk.py [--quick]
  ->  results/project/bn_graph.png, bn_cpts.md, bn_queries.md, bn_sampling.md, bn_segments.md,
      risk_route_change.md, risk_route_change.png
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch

import api
import fleet
import report
import risk
from config import RESULTS, load_params
from plot_grid import draw_grid
from report import save_table

OUT = RESULTS / "project"
QUERIES = [  # (label, (target, state), evidence, why)
    ("P(Delay | rain, rush hour)", ("Delay", "yes"), {"Weather": "rain", "RushHour": "yes"}, "the brief's example"),
    ("P(Delay | public event)", ("Delay", "yes"), {"PublicEvent": "yes"}, "our extra cause 1"),
    ("P(Delay | bad vehicle)", ("Delay", "yes"), {"VehicleCondition": "bad"}, "our extra cause 2"),
    ("P(Congestion=high | Delay)", ("Congestion", "high"), {"Delay": "yes"}, "explaining away (before)"),
    ("P(Congestion=high | Delay, bad vehicle)", ("Congestion", "high"), {"Delay": "yes", "VehicleCondition": "bad"},
     "explaining away (after): the bad vehicle explains the delay"),
    ("P(Delay)", ("Delay", "yes"), {}, "prior, no evidence"),
]


def hidden_truth(tw, node, combo):
    """The hidden world's own probability of the second state, for the learned-vs-true column (roots: '-')."""
    par = dict(zip(risk.PARENTS[node], combo))
    if node == "Congestion":
        k = tw.CONGESTION
        return risk.noisy_or(k["leak"], [k["rain"]] * (par["Weather"] == "rain") + [k["rush"]] * (par["RushHour"] == "yes")
                             + [k["event"]] * (par["PublicEvent"] == "yes"))
    if node == "Delay":
        d = tw.DELAY
        return risk.noisy_or(d["leak"], [d["congestion"]] * (par["Congestion"] == "high")
                             + [d["bad_vehicle"]] * (par["VehicleCondition"] == "bad") + [d["rain"]] * (par["Weather"] == "rain"))
    if node == "Weather":
        return tw.P_RAIN
    return None


def save_cpts(cpts, tw, n, stamp):
    rows = []
    for node in risk.NODES:
        par = risk.PARENTS[node]
        for combo in risk._combos(par):
            p = cpts[node][combo]
            true = hidden_truth(tw, node, combo)
            rows.append([node, ", ".join(f"{a}={b}" for a, b in zip(par, combo)) or "(none)", cpts[node][combo + ("n",)],
                         f"{p[0]:.3f}", f"{p[1]:.3f}", f"{p[0] + p[1]:.3f}", "-" if true is None else f"{true:.3f}"])
    save_table("bn_cpts", ["Node", "Parents", "Runs with these parents", f"P({'/'.join(['state 0'])})", "P(state 1)", "Sum",
                           "Hidden true P(state 1)"],
               rows, stamp, f"Project Task 3: probability tables learned by counting ({n:,} true-world runs, Laplace +1)",
               "States: Weather clear/rain, RushHour no/yes, PublicEvent no/yes, VehicleCondition good/bad, Congestion low/high, "
               "Delay no/yes. State 0 is the first of each pair. The last column is the hidden world's value, for checking only "
               "(the planner never sees it).")


def draw_graph(stamp):
    """bn_graph.png: the 6 nodes and their edges, with the v-structure used for explaining away highlighted."""
    pos = {"Weather": (0, 2), "RushHour": (0, 1), "PublicEvent": (0, 0), "Congestion": (2, 1), "VehicleCondition": (2, -0.3),
           "Delay": (4, 1)}
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for node, (x, y) in pos.items():
        ax.text(x, y, node, ha="center", va="center", fontsize=11, zorder=3,
                bbox=dict(boxstyle="round,pad=0.5", fc="#d8eff5" if node not in ("Congestion", "Delay") else "#f2a52e",
                          ec="#0a7490", lw=1.5))
    for child, pars in risk.PARENTS.items():
        for p in pars:
            v = (p, child) in (("Congestion", "Delay"), ("VehicleCondition", "Delay"))
            ax.add_patch(FancyArrowPatch(pos[p], pos[child], arrowstyle="-|>", mutation_scale=18, shrinkA=38, shrinkB=38,
                                         color="#c4283b" if v else "#566372", lw=2.4 if v else 1.4,
                                         connectionstyle="arc3,rad=-0.3" if (p, child) == ("Weather", "Delay") else "arc3"))
    ax.text(3, -0.75, "red = v-structure Congestion → Delay ← VehicleCondition (explaining away)", ha="center",
            fontsize=9, color="#c4283b")
    ax.set_xlim(-1, 5); ax.set_ylim(-1, 2.6); ax.axis("off")
    ax.set_title("Delivery-risk Bayesian network (6 nodes)", fontsize=12)
    fig.text(0.5, 0.01, stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "bn_graph.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def queries(cpts, exact, stamp, sizes):
    """Exact (pgmpy VE) answers and our rejection sampling at each n: estimate, |error|, accepted samples, runtime."""
    qrows, srows = [], []
    for k, (label, (var, st), ev, why) in enumerate(QUERIES):
        p = exact.p(var, st, ev)
        qrows.append([label, f"{p:.4f}", why])
        for n in sizes:
            est, acc, t = risk.rejection_sampling(cpts, (var, st), ev, n, seed=1000 * k + n)
            srows.append([label, f"{n:,}", f"{p:.4f}", f"{est:.4f}", f"{abs(est - p):.4f}", f"{acc:,} ({100 * acc / n:.1f}%)",
                          f"{1000 * t:.0f}"])
        print(f"  {label}: exact {p:.4f}", flush=True)
    save_table("bn_queries", ["Query", "Exact (pgmpy VE)", "Why"], qrows, stamp,
               "Project Task 3: exact inference on the learned network")
    save_table("bn_sampling", ["Query", "Samples n", "Exact", "Rejection sampling", "|Error|", "Accepted", "Runtime (ms)"],
               srows, stamp, "Project Task 3: our rejection sampling vs exact inference",
               "Seeded. Accepted = samples that agree with the evidence; only they count, so rare evidence needs a larger n.")


def segments_table(rm, s, stamp):
    """Mean P(delay) per named segment in a few situations (what the dispatcher's query_risk returns)."""
    rush = sorted(rm.truth.rush_slots)[0]
    calm = next(t for t in range(s["horizon_slots"]) if t not in rm.truth.rush_slots)
    sits = [(f"slot {calm}, clear, no event", calm, "clear", False), (f"slot {rush} (rush), clear, no event", rush, "clear", False),
            (f"slot {rush} (rush), rain, no event", rush, "rain", False), (f"slot {rush} (rush), rain, event on", rush, "rain", True)]
    rows = [[f"{i}: {seg}", len(risk.segment_cells(seg)), *[f"{rm.segment_risk(seg, t, wx, ev):.3f}" for _, t, wx, ev in sits]]
            for i, seg in enumerate(risk.SEGMENTS)]
    save_table("bn_segments", ["Segment (index: name)", "Road cells"] + [x[0] for x in sits], rows, stamp,
               "Project Task 3: mean P(delay) over each road segment",
               f"Segments = the 4 triangles cut by the grid diagonals (road cells only). Event centre {rm.truth.event_centre}, "
               f"radius {rm.truth.radius}. Rush slots {sorted(rm.truth.rush_slots)}.")


def route_change(rm, s, stamp):
    """Find the depot -> cell trip where risk-aware routing takes the biggest real detour (largest increase in plain cost,
    then largest risk-aware saving), over 4 situations with the event on, and plot it. Every reachable cell is tried, so
    the example is deterministic. Also counts how many depot trips change at all in each situation."""
    w = rm.w
    depot = s["depot"]
    rush = sorted(rm.truth.rush_slots)[0]
    calm = next(t for t in range(s["horizon_slots"]) if t not in rm.truth.rush_slots)
    best, counts = None, []
    for slot, wx in ((rush, "rain"), (rush, "clear"), (calm, "rain"), (calm, "clear")):
        costs = rm.costs(slot, wx, True)
        risk_of = lambda route, cg=costs: float(sum(cg[r][c] for r, c in route[1:]))
        n_changed = n_detour = 0
        cells = fleet.reachable_cells(depot)
        for goal in cells:
            a = api.plan(depot, [goal])
            b = api.plan(depot, [goal], costs=costs)
            if a["route"] == b["route"]:
                continue
            n_changed += 1
            n_detour += b["base_cost"] > a["base_cost"]
            key = (b["base_cost"] - a["base_cost"], risk_of(a["route"]) - risk_of(b["route"]))
            if best is None or key > best[0]:
                best = (key, goal, a, b, slot, wx, costs)
        counts.append([f"slot {slot}{' (rush)' if slot == rush else ''}, {wx}, event on", f"{n_changed}/{len(cells)}",
                       f"{n_detour}/{len(cells)}"])
    save_table("risk_route_counts", ["Situation", "Depot trips whose route changes", "... with a longer plain route"],
               counts, stamp, "Project Task 3: how often risk-aware costs change a depot -> cell route",
               f"λ = {rm.lam}; event centre {rm.truth.event_centre}, radius {rm.truth.radius}.")
    if best is None:
        print("  no depot trip changes its route under these risk costs (all routes kept)")
        return
    _, goal, a, b, slot, wx, costs = best
    risk_of = lambda route: float(sum(costs[r][c] for r, c in route[1:]))
    rows = [["Plain costs (OEL A*)", len(a["route"]) - 1, f"{a['base_cost']:.0f}", f"{risk_of(a['route']):.1f}"],
            ["Risk-aware costs c(1 + λP)", len(b["route"]) - 1, f"{b['base_cost']:.0f}", f"{risk_of(b['route']):.1f}"]]
    save_table("risk_route_change", ["Route", "Moves", "Plain cost", "Risk-aware cost"], rows, stamp,
               f"Project Task 3: a route that changes because of the risk (depot {depot} -> {goal})",
               f"Slot {slot}{' (rush hour)' if slot == rush else ''}, {wx}, public event on; λ = {rm.lam}. Chosen as the "
               "biggest plain-cost detour over every depot trip (risk_route_counts.md).")
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.8))
    p = rm.grid(slot, wx, True)
    for ax, (label, r) in zip(axes, (("Plain costs", a), ("Risk-aware costs", b))):
        draw_grid(ax, w.params, w.grid_np)
        im = ax.imshow(p, cmap="Reds", alpha=0.55, vmin=0, vmax=1, zorder=4)
        ax.plot([c for _, c in r["route"]], [rr for rr, _ in r["route"]], color="#0a7490", lw=3, zorder=6)
        ax.plot(goal[1], goal[0], marker="*", ms=16, color="#6247c4", zorder=7)
        ax.set_title(f"{label}: plain cost {r['base_cost']:.0f}, risk-aware cost {risk_of(r['route']):.1f}", fontsize=10)
    fig.colorbar(im, ax=axes, shrink=0.7, label="P(delay) from the network")
    fig.suptitle(f"Route depot {depot} → {goal}, slot {slot}{' (rush)' if slot == rush else ''}, {wx}, "
                 f"event at {rm.truth.event_centre}")
    fig.text(0.5, 0.02, stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "risk_route_change.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def build(params=None, n=None):
    """Learn the network from the true world. Returns (true world, learned CPTs, exact engine, risk map, settings).
    Shared with the control tower and the dispatcher so every part uses the same learned model."""
    s = fleet.settings(params)
    tw = risk.TrueWorld(s)
    rows = tw.simulate(n or s["bn_runs"])
    cpts = risk.learn_cpts(rows)
    exact = risk.Exact(risk.build_network(cpts))
    return tw, cpts, exact, risk.RiskMap(exact, tw, s), s, len(rows)


def main(quick=False):
    OUT.mkdir(parents=True, exist_ok=True)
    report.RESULTS = OUT
    params = load_params()
    stamp = params["stamp"]
    print(stamp)
    tw, cpts, exact, rm, s, n = build(params)
    print(f"learned from {n} runs; event centre {tw.event_centre}", flush=True)
    save_cpts(cpts, tw, n, stamp)
    draw_graph(stamp)
    queries(cpts, exact, stamp, (1_000, 20_000) if quick else (1_000, 100_000))
    segments_table(rm, s, stamp)
    route_change(rm, s, stamp)
    print(stamp)


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
