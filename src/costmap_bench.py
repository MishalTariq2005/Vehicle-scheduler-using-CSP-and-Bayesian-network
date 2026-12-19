"""Part A: benchmark the vectorised cost map against the pure-Python loop.

Run:  python src/costmap_bench.py  ->  results/costmap_benchmark.md, results/costmap_benchmark.png
"""
import timeit

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from config import RESULTS, ROOT, load_params
from world import build_cost_map, build_cost_map_loop


def time_both(grid, tc, repeats=7):
    """Best-of-N time per call for both versions. Why best-of: the minimum is the run least
    disturbed by the OS, the standard way timeit results are reported."""
    n_calls = max(1, 20000 // grid.size)                  # small grids: many calls so timing is measurable
    vec = min(timeit.repeat(lambda: build_cost_map(grid, tc), number=n_calls, repeat=repeats)) / n_calls
    glist = grid.tolist()                                  # loop version gets plain lists (fair: its natural input)
    loop = min(timeit.repeat(lambda: build_cost_map_loop(glist, tc), number=n_calls, repeat=repeats)) / n_calls
    return vec, loop


def main():
    """Our 20x20 grid plus tiled copies (40 = max OEL size, then larger) to show how speed-up grows
    with size. Why tile our own grid: same terrain mix, only the size changes."""
    p = load_params()
    grid = np.load(ROOT / f"grid_{p['instance_id']}.npy")
    tc = p["terrain_cost"]
    assert np.array_equal(build_cost_map(grid, tc), np.array(build_cost_map_loop(grid.tolist(), tc))), "versions differ!"

    rows = []
    for k in (1, 2, 5, 10, 25):
        g = np.tile(grid, (k, k))
        vec, loop = time_both(g, tc)
        rows.append((g.shape[0], vec * 1e6, loop * 1e6, loop / vec))
        print(f"{g.shape[0]:>4}x{g.shape[0]:<4} vectorised {vec*1e6:10.1f} us   loop {loop*1e6:10.1f} us   speed-up {loop/vec:6.1f}x")

    md = [f"# Cost-map benchmark\n\n{p['stamp']}\n",
          "Both versions produce identical arrays (asserted). Times are best of 7 repeats, per call.\n",
          "| Grid | Vectorised (µs) | Python loop (µs) | Speed-up |", "|---|---|---|---|"]
    md += [f"| {n}×{n}{' (ours)' if n == grid.shape[0] else ''} | {v:.1f} | {l:.1f} | {s:.1f}× |" for n, v, l, s in rows]
    (RESULTS / "costmap_benchmark.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    sizes = [r[0] for r in rows]
    ax.loglog(sizes, [r[1] for r in rows], "o-", label="vectorised NumPy")
    ax.loglog(sizes, [r[2] for r in rows], "s-", label="pure-Python loop")
    for n, v, l, s in rows:
        ax.annotate(f"{s:.0f}×", (n, l), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)
    ax.set_xticks(sizes, [str(s) for s in sizes]); ax.minorticks_off()
    ax.set_xlabel("grid side length n (n×n cells)"); ax.set_ylabel("time per call (µs)")
    ax.set_title("Cost map: vectorised vs loop (labels = speed-up)"); ax.legend()
    fig.text(0.5, -0.04, p["stamp"], ha="center", fontsize=7)
    fig.savefig(RESULTS / "costmap_benchmark.png", dpi=150, bbox_inches="tight")
    print(p["stamp"])


if __name__ == "__main__":
    main()
