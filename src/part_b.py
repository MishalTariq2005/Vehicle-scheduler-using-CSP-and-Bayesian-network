"""Part B experiments: every table and figure for route planning.

Run:  python src/part_b.py  ->  results/b_*.md|csv|png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from config import RESULTS, cms_seed
from heuristics import Heuristics, admissibility_on_path, consistency_check
from plot_grid import draw_grid
from report import fmt_ci, mean_ci, save_table
from search import DeliveryProblem, astar, bfs, dls, greedy, ids, infeasible_reason, measure, ucs, weighted_astar
from world import World, make_scenarios

BUDGET = 300_000          # node budget for DLS/IDS so they stop in seconds instead of hours
OUT = RESULTS


def configs(H):
    """(label, function, extra args) for every algorithm/heuristic we compare.
    Why one list: the main table and the 30-scenario table use exactly the same configurations."""
    return [
        ("UCS (h=0)", ucs, ()),
        ("A* Manhattan×2", astar, (H.manhattan,)),
        ("A* farthest×2", astar, (H.farthest,)),
        ("A* ours (no fuel check)", astar, (H.ours_no_fuel,)),
        ("A* ours", astar, (H.ours,)),
        ("Weighted A* ours w=1.2", weighted_astar, (H.ours, 1.2)),
        ("Weighted A* ours w=5", weighted_astar, (H.ours, 5.0)),
        ("Weighted A* Manhattan w=3", weighted_astar, (H.manhattan, 3.0)),
        ("Greedy ours", greedy, (H.ours,)),
    ]


def row(label, r, opt):
    """One table row; 'gap' = % more expensive than the optimal (A* ours) plan."""
    gap = f"{100 * (r['cost'] - opt) / opt:.1f}%" if r["cost"] is not None else "-"
    return [label, r["status"], r["cost"] if r["cost"] is not None else "-", r["moves"] or "-", r["expanded"],
            f"{1000 * r['runtime_s']:.0f}", f"{r['peak_kb']:.0f}", gap]


def main_instance(w):
    """All six algorithms (+ variants) on our real instance."""
    p = DeliveryProblem(w)
    H = Heuristics(p)
    measure(astar, p, H.ours)                          # warm-up: fills MST cache, imports, allocator
    best = measure(astar, p, H.ours)
    opt = best["cost"]
    b = measure(bfs, p)
    rows = [row("BFS", b, opt)]
    rows.append(row(f"DLS (limit={b['moves']})", measure(dls, p, b["moves"], max_expanded=BUDGET), opt))
    rows.append(row("IDS", measure(ids, p, max_expanded=BUDGET), opt))
    for label, fn, args in configs(H):
        rows.append(row(label, best if label == "A* ours" else measure(fn, p, *args), opt))
    save_table("b_main", ["Algorithm", "Status", "Cost", "Moves", "Nodes expanded", "Runtime (ms)", "Peak mem (KB)", "Gap vs optimal"],
               rows, w.stamp, "Part B: all planners on instance fb8c20d6",
               f"State = (pos, delivered set, fuel). Optimal cost = {opt}. DLS/IDS node budget = {BUDGET:,}.")
    return p, H, best


UNINFORMED = ("BFS", "DLS (limit = BFS moves)", "IDS")


def uninformed(p):
    """BFS (2M node budget, like the informed rows) and DLS/IDS (the BUDGET used in b_main) on one scenario.
    DLS gets BFS's move count as its limit: the smallest limit that can contain a solution."""
    b = measure(bfs, p, max_expanded=2_000_000)
    limit = b["moves"] or 200
    return {"BFS": b, "DLS (limit = BFS moves)": measure(dls, p, limit, max_expanded=BUDGET),
            "IDS": measure(ids, p, max_expanded=BUDGET)}


def scenarios(w, n=30):
    """Comparison of every algorithm over n seeded scenarios: mean ± 95% CI of each metric.
    A run that hits its node budget has no cost; its row says 'budget hit k/n' and the cost/gap means use the
    finished runs only (nodes, time and memory use every run)."""
    data = {}
    for i, (start, stops) in enumerate(make_scenarios(w, n)):
        p = DeliveryProblem(w, start=start, stops=stops)
        H = Heuristics(p)
        measure(astar, p, H.ours)                      # warm-up
        res = {label: measure(fn, p, *args, max_expanded=2_000_000) for label, fn, args in configs(H)}
        res.update(uninformed(p))
        opt = res["A* ours"]["cost"]
        for label, r in res.items():
            d = data.setdefault(label, {"exp": [], "ms": [], "kb": [], "cost": [], "gap": [], "worse": 0, "h0": [], "hit": 0})
            d["exp"].append(r["expanded"]); d["ms"].append(1000 * r["runtime_s"]); d["kb"].append(r["peak_kb"])
            d["cost"].append(r["cost"])
            d["hit"] += r["status"] == "node_limit"
            if r["cost"] is not None:
                d["gap"].append(100 * (r["cost"] - opt) / opt)
                d["worse"] += r["cost"] > opt + 1e-9
        for name in ("ours", "manhattan", "farthest"):            # how close each h is to the truth at the start
            data.setdefault("h0_" + name, []).append(getattr(H, name)(p.initial_state()) / opt)
        print(f"scenario {i + 1}/{n} done (optimal {opt})")
    labels = list(UNINFORMED) + [c[0] for c in configs(Heuristics(DeliveryProblem(w)))]
    rows = [[lab, fmt_ci(data[lab]["exp"], 0), fmt_ci(data[lab]["ms"]), fmt_ci(data[lab]["kb"], 0),
             fmt_ci(data[lab]["cost"]) if data[lab]["gap"] else "-", fmt_ci(data[lab]["gap"], 2) if data[lab]["gap"] else "-",
             f"{data[lab]['worse']}/{n - data[lab]['hit']}", f"budget hit {data[lab]['hit']}/{n}"] for lab in labels]
    save_table("b_scenarios", ["Configuration", "Nodes expanded", "Runtime (ms)", "Peak mem (KB)", "Cost", "Gap vs optimal (%)",
                               "# worse plans", "Budget hit"],
               rows, w.stamp, f"Part B: {n} seeded scenarios (mean ± 95% CI)",
               "Each scenario: random start + 5 random stops on our map (stations, one-way streets, capacity 140 kept), seeded "
               f"from our CMS IDs. Node budget: 2,000,000 for BFS and the best-first rows, {BUDGET:,} for DLS/IDS (as in b_main). "
               "Cost and gap are over the runs that finished; '# worse plans' counts finished runs costlier than A* ours.")
    h0 = [[name, fmt_ci(data["h0_" + name], 3), f"{min(data['h0_' + name]):.3f}", f"{max(data['h0_' + name]):.3f}"]
          for name in ("ours", "manhattan", "farthest")]
    save_table("b_h_quality", ["Heuristic", "h(start)/C* mean ± CI", "min", "max"], h0, w.stamp,
               "Heuristic informedness at the start state (1.0 = perfect, >1 would be inadmissible)")
    return data


def consistency(w, p, H, best):
    """Empirical consistency (all edges among 100k reachable states) + admissibility on the optimal path."""
    rows = []
    for name, h in H.all().items():
        c = consistency_check(p, h, 100_000)
        adm = admissibility_on_path(p, h, best["path"])
        ratios = [hv / rem for hv, rem in adm if rem > 0]
        rows.append([name, c["states"], c["edges"], c["violations"], c["worst_gap"],
                     sum(hv > rem + 1e-9 for hv, rem in adm), f"{np.mean(ratios):.3f}", f"{max(ratios):.3f}"])
    save_table("b_consistency", ["Heuristic", "States checked", "Edges checked", "Consistency violations", "Worst gap",
                                 "Admissibility violations on optimal path", "mean h/true", "max h/true"],
               rows, w.stamp, "Part B: empirical consistency and admissibility on instance fb8c20d6")
    return admissibility_on_path(p, H.ours, best["path"])


def ids_vs_astar(w):
    """IDS vs A* on single-stop sub-problems of growing depth, then under a memory limit.
    Why single-stop: IDS is exponential in depth, so only short problems finish; this is
    exactly the behaviour we want to show."""
    rng = np.random.default_rng(cms_seed("ids"))
    MEM_LIMIT = 300                                     # max states an algorithm may keep in memory
    rows, plot = [], []
    for depth in (4, 6, 8, 10, 12, 14, 16, 18):
        target = w.stops[int(rng.integers(len(w.stops)))]
        cells = [c for c, d in w.steps_to(target).items() if d == depth]
        if not cells:
            continue
        start = cells[int(rng.integers(len(cells)))]
        p = DeliveryProblem(w, start=start, stops=[target])
        H = Heuristics(p)
        r_ids = measure(ids, p, max_expanded=BUDGET)
        r_nocyc = measure(ids, p, max_expanded=BUDGET, cycle_check=False)
        r_a = measure(astar, p, H.ours)
        r_am = measure(astar, p, H.manhattan)
        r_lim = measure(astar, p, H.manhattan, max_stored=MEM_LIMIT)
        r_ucs_lim = measure(ucs, p, max_stored=MEM_LIMIT)
        rows.append([depth, f"{start}->{target}",
                     f"{r_ids['status']} / {r_ids['expanded']} / {r_ids['peak_kb']:.0f}KB / {1000 * r_ids['runtime_s']:.0f}ms",
                     f"{r_nocyc['status']} / {r_nocyc['expanded']}",
                     f"{r_a['expanded']} / {r_a['stored']} st / {r_a['peak_kb']:.0f}KB",
                     f"{r_am['expanded']} / {r_am['stored']} st / {r_am['peak_kb']:.0f}KB",
                     r_lim["status"], r_ucs_lim["status"],
                     f"{r_ids['cost']} vs {r_a['cost']}"])
        plot.append((depth, r_ids, r_a, r_am, r_nocyc))
    save_table("b_ids_vs_astar",
               ["Depth (moves)", "Start->stop", "IDS: status / nodes / peak / time", "IDS without cycle check: status / nodes",
                "A* ours: nodes / stored / peak", "A* Manhattan: nodes / stored / peak",
                f"A* Manhattan, limit {MEM_LIMIT} states", f"UCS, limit {MEM_LIMIT} states", "Cost IDS vs A*"],
               rows, w.stamp, "Part B: IDS vs A* (single-stop sub-problems of growing depth)",
               f"IDS stores only its current path (depth+1 states). Memory limit = at most {MEM_LIMIT} states stored. "
               f"Node budget for IDS = {BUDGET:,}. IDS minimises MOVES, so its cost can exceed A*'s.")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    d = [x[0] for x in plot]
    a1.semilogy(d, [x[1]["expanded"] for x in plot], "o-", label="IDS (path cycle check)")
    a1.semilogy(d, [x[4]["expanded"] for x in plot], "x--", label="IDS (no cycle check)")
    a1.semilogy(d, [x[3]["expanded"] for x in plot], "s-", label="A* Manhattan")
    a1.semilogy(d, [x[2]["expanded"] for x in plot], "^-", label="A* ours")
    a1.axhline(BUDGET, color="grey", ls=":", lw=1); a1.text(d[0], BUDGET * 1.2, "IDS node budget", fontsize=7)
    a1.set_xlabel("solution depth (moves)"); a1.set_ylabel("nodes expanded (log)"); a1.legend(fontsize=7, loc="lower right"); a1.set_title("Time")
    a2.semilogy(d, [x[1]["stored"] for x in plot], "o-", label="IDS: states stored (path)")
    a2.semilogy(d, [x[3]["stored"] for x in plot], "s-", label="A* Manhattan: states stored")
    a2.semilogy(d, [x[2]["stored"] for x in plot], "^-", label="A* ours: states stored")
    a2.axhline(MEM_LIMIT, color="red", ls=":", lw=1); a2.text(d[0], MEM_LIMIT * 1.15, "memory limit", fontsize=7, color="red")
    a2.set_xlabel("solution depth (moves)"); a2.set_ylabel("states kept in memory (log)"); a2.legend(fontsize=7); a2.set_title("Memory")
    fig.suptitle("IDS vs A*: IDS trades time for memory")
    fig.text(0.5, -0.03, w.stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "b_ids_vs_astar.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def figures(w, best, adm, data):
    """Route + fuel profile, heuristic accuracy along the optimal path, nodes-expanded bars."""
    path = best["path"]
    fig = plt.figure(figsize=(13, 6.5))
    ax = fig.add_subplot(1, 2, 1)
    draw_grid(ax, w.params, w.grid_np, route=[s[0] for s in path])
    ax.set_title(f"A* (our heuristic): cost {best['cost']}, {best['moves']} moves", fontsize=9)
    ax2 = fig.add_subplot(2, 2, 2)
    ax2.step(range(len(path)), [s[2] for s in path], where="post", color="darkorange")
    for i, s in enumerate(path):
        if s[0] in w.stations and i:
            ax2.axvline(i, color="gold", lw=1)
        if s[0] in w.stop_index and i:
            ax2.axvline(i, color="crimson", lw=1, ls="--")
    ax2.set_ylabel("fuel"); ax2.set_title("Fuel along the plan (gold = station, red = delivery)", fontsize=9)
    ax3 = fig.add_subplot(2, 2, 4)
    ax3.plot([rem for _, rem in adm], label="true remaining cost h*")
    ax3.plot([h for h, _ in adm], label="our h")
    ax3.set_xlabel("step along optimal plan"); ax3.set_ylabel("cost"); ax3.legend(fontsize=8)
    ax3.set_title("Our h never exceeds the true remaining cost", fontsize=9)
    fig.text(0.5, 0.01, w.stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "b_route_fuel.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    if data is None:                                   # quick mode: keep the existing scenario figure
        return

    labels = [l for l in data if not l.startswith("h0_")]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    m = [mean_ci(data[l]["exp"]) for l in labels]
    ax.bar(range(len(labels)), [x[0] for x in m], yerr=[x[1] for x in m], capsize=3, color="steelblue")
    ax.set_yscale("log"); ax.set_xticks(range(len(labels)), labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("nodes expanded (mean ± 95% CI, log)")
    ax.set_title(f"Nodes expanded over {len(data[labels[0]]['exp'])} seeded scenarios")
    fig.text(0.5, -0.22, w.stamp, ha="center", fontsize=8)
    fig.savefig(OUT / "b_nodes_expanded.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def routes_compare(w, p, H):
    """b_routes_compare.png: the routes of A* ours, BFS and Greedy ours on our instance, side by side.
    Why these three: optimal cost (A*) vs fewest moves (BFS) vs fastest-to-plan but myopic (Greedy)."""
    runs = [("A* ours", astar(p, H.ours)), ("BFS", bfs(p)), ("Greedy ours", greedy(p, H.ours))]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.8))
    for ax, (label, r) in zip(axes, runs):
        draw_grid(ax, w.params, w.grid_np, route=[s[0] for s in r["path"]])
        ax.set_title(f"{label}: cost {r['cost']:.0f}, {r['moves']} moves, {r['expanded']} nodes", fontsize=10)
    fig.text(0.5, 0.01, w.stamp, ha="center", fontsize=9)
    fig.savefig(OUT / "b_routes_compare.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def plan_summary(w, path):
    """Delivery order (S1..S5 = instance stop numbers) and station visits along a path."""
    order, stations, prev = [], 0, frozenset()
    for i, s in enumerate(path):
        if s[1] != prev:
            order.append(f"S{w.stop_index[s[0]] + 1}")
            prev = s[1]
        stations += i > 0 and s[0] in w.stations
    return " → ".join(order), stations


def twist_effect(w):
    """Optimal plan with each twist switched off. Why: shows each twist really changes the
    problem (cost, delivery order, station visits), not just the UI."""
    from config import load_params
    rows = []
    for label, flags in [("All twists on", {}), ("Heavy Cargo off", {"heavy_cargo": False}),
                         ("One-way off", {"one_way": False}), ("Fuel off (=> Heavy Cargo irrelevant)", {"fuel": False})]:
        params = load_params()
        params["twists_enabled"] = {**params["twists_enabled"], **flags}
        wv = World(params)
        p = DeliveryProblem(wv)
        r = astar(p, Heuristics(p).ours)
        order, st = plan_summary(wv, r["path"])
        fuels = [s[2] for s in r["path"]] if wv.fuel_on else None
        rows.append([label, r["cost"], r["moves"], order, st, min(fuels) if fuels else "-", r["expanded"]])
    save_table("b_twist_effect", ["Setting", "Optimal cost", "Moves", "Delivery order", "Station visits", "Min fuel on plan", "A* nodes"],
               rows, w.stamp, "Part B: effect of each twist on the optimal plan (A*, our heuristic)")


def main(quick=False):
    """quick=True skips the 30-scenario sweep (~10 min, mostly the weak baselines) so a live
    viva change reruns in about a minute; the main-instance tables are still regenerated."""
    global BUDGET
    if quick:                                          # quick viva rerun: smaller DLS/IDS node budget
        BUDGET = 60_000
    w = World()
    print(w.stamp)
    msg = infeasible_reason(w)
    if msg:
        print(msg)
        return
    twist_effect(w)
    p, H, best = main_instance(w)
    adm = consistency(w, p, H, best)
    routes_compare(w, p, H)
    ids_vs_astar(w)
    data = None if quick else scenarios(w)
    figures(w, best, adm, data)


if __name__ == "__main__":
    import sys
    main(quick="--quick" in sys.argv)
