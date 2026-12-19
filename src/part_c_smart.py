"""Part C experiments re-run against the CHASER (SMART) only (config.yaml game.rival_upgrade).

Run:  python src/part_c_smart.py [--budget SECONDS]
      ->  results/smart_chaser/c_node_counts.*, c_weight_tuning.*, c_games.*, c_slip_replanning.*, c_tuned_weights.json
Same code, seeds and table format as src/part_c.py (node counts, weight tuning, 30 games per agent, slip sweep);
only the rival settings differ (near-route lair, patrol, memory, cut-off, anti-loop). The original results/c_*.md
are no longer produced: the smart chaser is our only chaser. Games run on all CPU cores and every finished game is cached in results/smart_chaser/_cache.pkl,
so the run can be stopped and resumed (re-run the same command until it prints ALL DONE).
"""
import json
import multiprocessing as mp
import pickle
import sys
import time

import part_c
import report
from config import RESULTS, ROOT, cms_seed
from game import Context
from search import infeasible_reason
from simulator import run_game
from world import World

OUT = RESULTS / "smart_chaser"
CACHE = OUT / "_cache.pkl"
KEEP_OUT = ("frames", "events", "trace", "slip_cells")     # large UI-only fields are not cached
_W = {}


def smart_cfg(w):
    cfg = w.params["game"]
    return {**cfg, "agent_depth": cfg["agent_depth"] or w.params["adversary_search_depth"], **cfg["rival_upgrade"]}


def key(cfg, tag, i, weights, kw):
    return json.dumps([cfg, tag, i, weights, kw], sort_keys=True, default=str)


def _init():
    w = World()
    cfg = smart_cfg(w)
    _W["ctx"] = Context(w, cfg["weights"], cfg["window_radius"], cfg["chaser_terrain"])


def _job(args):
    cfg, tag, i, weights, kw = args
    ctx = _W["ctx"]
    ctx.weights = dict(weights)
    g = run_game(ctx, cms_seed(f"{tag}-{i}"), cfg, **kw)
    return key(cfg, tag, i, weights, kw), {k: v for k, v in g.items() if k not in KEEP_OUT}


def load_cache():
    return pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}


def fill(jobs, cache, deadline):
    """Run the jobs that are not cached yet, in parallel, until the deadline. Returns True if all are done."""
    todo = [j for j in jobs if key(*j) not in cache]
    if not todo:
        return True
    print(f"  running {len(todo)} games ...", flush=True)
    with mp.Pool(mp.cpu_count(), initializer=_init) as pool:
        for k, g in pool.imap_unordered(_job, todo):
            cache[k] = g
            CACHE.write_bytes(pickle.dumps(cache))
            if time.time() > deadline:
                pool.terminate()
                break
    return all(key(*j) in cache for j in jobs)


def cached_play(cache):
    def play(ctx, cfg, n, tag, weights, **kw):
        return [cache[key(cfg, tag, i, dict(weights), kw)] for i in range(n)]
    return play


def old_vs_new(ctx, cfg, old, new, n):
    """Old (zero weights allowed) vs new (all 5 weights > 0) tuned agent on the same evaluation games:
    W/D/L with Wilson CIs, captures, replans (after a slip / to evade the chaser) and Alpha-Beta nodes per game."""
    rows = []
    for label, wts in (("Old tuned (zeros allowed)", old), ("New tuned (all 5 > 0)", new)):
        games = part_c.play(ctx, cfg, n, "game", wts)
        rows.append([label, ", ".join(f"{k}={v}" for k, v in wts.items()), *part_c.wdl(games),
                     report.fmt_ci([g["captures"] for g in games], 2), report.fmt_ci([g["slip_replans"] for g in games]),
                     report.fmt_ci([g["evade_replans"] for g in games]),
                     report.fmt_ci([g["slip_replans"] + g["evade_replans"] for g in games]),
                     f"{sum(g['slip_replans'] + g['evade_replans'] > 0 for g in games)}/{n}",
                     report.fmt_ci([g["ab_nodes"] for g in games], 0)])
    report.save_table("c_old_vs_new", ["Agent", "Weights", "Win [95% CI]", "Draw [95% CI]", "Loss [95% CI]", "Captures/game",
                                       "Slip replans/game", "Evade replans/game", "All replans/game", "Games with a replan",
                                       "Alpha-Beta nodes/game"],
                      rows, ctx.w.stamp, f"Part C (project Task 1): old vs new tuned weights, {n} games each vs the smart "
                      "chaser (seeds 'game-i', Wilson 95% CIs)",
                      "Same games, seeds and rival; only the evaluation weights differ.")


def main(budget, quick=False):
    """Smart-chaser Part C. Project Task 1 fix: the tuning grid now has every weight > 0, so all 5 features are used.
    The old grid (zeros allowed) is still scored from the cache and saved as c_weight_tuning_with_zero.md as evidence."""
    deadline = time.time() + budget
    OUT.mkdir(parents=True, exist_ok=True)
    report.RESULTS = OUT
    part_c.OUT = OUT
    w = World()
    cfg = smart_cfg(w)
    print(w.stamp, "| rival = chaser (smart):", cfg["rival_upgrade"], flush=True)
    if infeasible_reason(w):
        print(infeasible_reason(w))
        return
    ctx = Context(w, cfg["weights"], cfg["window_radius"], cfg["chaser_terrain"])
    base = dict(cfg["weights"])
    if quick:      # live viva rerun: the full run's tuned weights, 10 games per agent, node counts
        tuned = json.loads((ROOT / "results" / "smart_chaser" / "c_tuned_weights.json").read_text(encoding="utf-8"))["weights"]
        print(f"quick mode: reusing tuned weights {tuned}", flush=True)
        part_c.final_games(ctx, cfg, base, tuned, 10)
        part_c.node_counts(ctx, cfg, tuned, w.params["adversary_search_depth"])
        return
    cache = load_cache()
    # 1) weight tuning (relentless smart chaser, seeds tune-i): old grid (evidence) + new all-positive grid
    tune_cfg = {**cfg, "chaser_sight": 99}
    weights = [{**base, "chase": c, "fuel": f, "escape": e, **({"cargo": g} if g is not None else {})}
               for grid in (part_c.ZERO_GRID, part_c.POSITIVE_GRID) for c, f, e, g in grid]
    if not fill([(tune_cfg, "tune", i, wts, {}) for wts in weights for i in range(12)], cache, deadline):
        print("NOT DONE (tuning) - run again", flush=True)
        return
    part_c.play = cached_play(cache)
    old = part_c.tune(ctx, cfg, base, 12, part_c.ZERO_GRID, "c_weight_tuning_with_zero", save_json=False)
    tuned = part_c.tune(ctx, cfg, base, 12, part_c.POSITIVE_GRID)
    # 2) evaluation games per agent (+ the old tuned agent, for old -> new) + 3) slip sweep
    n = cfg["n_games"]
    jobs = []
    for wts, c, kw in ((tuned, cfg, {}), (old, cfg, {}), (base, cfg, {}), (tuned, {**cfg, "fuel_reserve": 0}, {}),
                       (tuned, cfg, {"mode": "plan_only"})):
        jobs += [(c, "game", i, dict(wts), kw) for i in range(n)]
    for p in (0.0, 0.18, 0.3, 0.5):
        jobs += [(cfg, "game", i, dict(tuned), {"slip": p}) for i in range(30)]
    if not fill(jobs, cache, deadline):
        print("NOT DONE (games) - run again", flush=True)
        return
    part_c.final_games(ctx, cfg, base, tuned, n)
    part_c.slip_analysis(ctx, cfg, tuned, 30)
    old_vs_new(ctx, cfg, old, tuned, n)
    # 4) node counts per depth with the new weights (positions come from games played with them)
    part_c.node_counts(ctx, cfg, tuned, w.params["adversary_search_depth"])
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    b = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9
    main(b, quick="--quick" in sys.argv)
