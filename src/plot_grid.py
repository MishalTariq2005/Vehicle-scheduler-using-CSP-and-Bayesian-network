"""Draw the city exactly like the UI grid (same palette, src/ui_theme.py): terrain tiles, obstacles, one-way chevrons,
charging-station bolts, depot D, stops S1..S5, the dashed A* route, and the stamp.

Run:  python src/plot_grid.py   ->  results/grid.png (light theme) and results/grid_dark.png (dark theme)
"""
import re

import matplotlib
matplotlib.use("Agg")                       # no window needed; just save the file
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch, Polygon

from config import RESULTS, ROOT, load_params
from ui_theme import THEMES
from world import DIRS, TERRAIN_ORDER


def col(c):
    """CSS colour -> matplotlib colour ('rgba(r,g,b,a)' becomes an RGBA tuple)."""
    m = re.fullmatch(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", c)
    return (int(m[1]) / 255, int(m[2]) / 255, int(m[3]) / 255, float(m[4])) if m else c


def tile(ax, r, c, size, color, **kw):
    """A rounded square centred on cell (r, c), like the UI's tiles."""
    h = size / 2
    ax.add_patch(FancyBboxPatch((c - h, r - h), size, size, boxstyle=f"round,pad=0,rounding_size={size * 0.15}",
                                fc=color, **kw))


def draw_grid(ax, params, grid, route=None, chaser=None, agent=None, theme="light", done=()):
    """Draw everything on a given matplotlib axis, in the UI's style.
    Why an axis argument: the report figures (grid.png, b_route_fuel.png) reuse the same drawing code."""
    T = {k: col(v) for k, v in THEMES[theme].items()}
    n = len(grid)
    tw = params["twists_enabled"]
    ax.set_facecolor(T["grid-line"])
    terr = [T["t-road"], T["t-grass"], T["t-mud"], T["t-ford"]]
    for r in range(n):
        for c in range(n):
            v = int(grid[r][c])
            tile(ax, r, c, 0.9, T["t-obstacle"] if v < 0 else terr[v], ec="none")
    if tw["one_way"]:                                   # chevrons pointing along the allowed direction
        for r, c, d in params.get("one_way_cells", []):
            dr, dc = DIRS[d]
            pr, pc = -dc, dr                            # perpendicular
            pts = [(c - .12 * dc + .2 * pc, r - .12 * dr + .2 * pr), (c + .14 * dc, r + .14 * dr),
                   (c - .12 * dc - .2 * pc, r - .12 * dr - .2 * pr)]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=T["arrow"], lw=1.6, solid_capstyle="round")
    if tw["fuel"]:                                      # lightning bolt with a panel-coloured outline
        bolt = np.array([(.05, -.34), (-.17, .03), (-.01, .03), (-.05, .34), (.17, -.03), (.01, -.03)])
        for r, c in params["charging_stations"]:
            ax.add_patch(Polygon(bolt + (c, r), closed=True, fc=T["station"], ec=T["panel"], lw=1.2, zorder=4))
    if route and len(route) > 1:                        # dashed planned path
        ax.plot([c for _, c in route], [r for r, _ in route], color=T["path"], lw=2, ls=(0, (3, 2)), zorder=5)
    r, c = params["start"]
    tile(ax, r, c, 0.76, "none", ec=T["accent"], lw=2, zorder=6)
    ax.text(c, r, "D", ha="center", va="center", color=T["accent"], fontsize=8, weight="bold", zorder=7)
    for i, (r, c) in enumerate(params["delivery_stops"]):
        ok = i in done
        tile(ax, r, c, 0.8, T["stop-done"] if ok else T["stop"], ec="none", zorder=6)
        ax.text(c, r, "✓" if ok else f"S{i + 1}", ha="center", va="center", color=T["on-stop"], fontsize=7,
                weight="bold", zorder=7)
    if chaser:
        ax.plot(chaser[1], chaser[0], marker="D", ms=11, color=T["rival"], mec=T["panel"], mew=1.5, zorder=8)
    if agent:
        ax.plot(agent[1], agent[0], marker="o", ms=11, color=T["accent"], mec=T["panel"], mew=2, zorder=8)
    ax.set_xlim(-.5, n - .5)
    ax.set_ylim(n - .5, -.5)
    ax.set_aspect("equal")
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.tick_params(labelsize=6, colors=T["muted"], length=0)
    for s in ax.spines.values():
        s.set_visible(False)


def legend_handles(params, theme="light"):
    """Legend entries incl. terrain costs, so the figure is readable on its own (same items as the UI legend)."""
    T = {k: col(v) for k, v in THEMES[theme].items()}
    tc = params["terrain_cost"]
    sq = dict(marker="s", ls="", ms=10, mec="none")
    return ([Patch(color=T[f"t-{t}"], label=f"{t} (cost {tc[t]})") for t in TERRAIN_ORDER]
            + [Patch(color=T["t-obstacle"], label="obstacle"),
               Line2D([], [], marker="s", ls="", ms=10, mfc="none", mec=T["accent"], mew=2, label="depot D (start)"),
               Line2D([], [], color=T["stop"], label="delivery stop S1–S5", **sq),
               Line2D([], [], marker=r"$⚡$", ls="", ms=11, color=T["station"], label="charging station"),
               Line2D([], [], marker=">", ls="", ms=7, color=T["arrow"], label="one-way street"),
               Line2D([], [], color=T["path"], lw=2, ls=(0, (3, 2)), label="optimal A* route")])


def save(params, grid, route, theme, name):
    """One themed figure with title, legend and stamp."""
    T = THEMES[theme]
    fig, ax = plt.subplots(figsize=(10.5, 8.5), facecolor=T["panel"])
    draw_grid(ax, params, grid, route=route, theme=theme)
    leg = ax.legend(handles=legend_handles(params, theme), loc="upper left", bbox_to_anchor=(1.02, 1), fontsize=8,
                    frameon=False, labelcolor=T["text"])
    leg.set_title("Legend", prop={"size": 9, "weight": "bold"})
    leg.get_title().set_color(T["text"])
    ax.set_title(f"Grid city // instance {params['instance_id']} · {len(grid)}×{len(grid)}  |  fuel cap {params['fuel_capacity']}"
                 f"  |  slip {params['slip_probability']}  |  chaser depth {params['adversary_search_depth']}",
                 fontsize=10, color=T["text"], weight="bold", loc="left")
    fig.text(0.5, 0.01, params["stamp"], ha="center", fontsize=8, color=T["muted"])
    out = RESULTS / name
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=T["panel"])
    plt.close(fig)
    print(f"saved {out}")


def main():
    """Save results/grid.png (light) and grid_dark.png (dark) with the optimal A* route, like the app's Route Planning view.
    Why save to results/: run_all.py regenerates everything there."""
    from heuristics import Heuristics
    from search import DeliveryProblem, astar
    from world import World
    params = load_params()
    grid = np.load(ROOT / f"grid_{params['instance_id']}.npy")
    prob = DeliveryProblem(World(params))
    res = astar(prob, Heuristics(prob).ours)
    route = [s[0] for s in res["path"]] if res["path"] else None
    RESULTS.mkdir(exist_ok=True)
    print(params["stamp"])
    save(params, grid, route, "light", "grid.png")
    save(params, grid, route, "dark", "grid_dark.png")


if __name__ == "__main__":
    main()
