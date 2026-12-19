"""Part C experiments: node counts, weight tuning, 40 games with CIs, slip/replanning analysis.

Run:  python src/part_c.py [--quick]  ->  results/c_rival_upgrade.md|csv (no rival vs smart chaser) and results/c_no_rival.md|csv
The smart-chaser experiments (node counts, weight tuning, 30 games per agent, slip sweep) are run by src/part_c_smart.py,
which reuses this file's functions and writes results/smart_chaser/.
      python src/part_c.py [--quick] --rival-upgrade  ->  only results/c_rival_upgrade.md|csv (no rival / original / smart chaser)
      python src/part_c.py [--quick] --no-rival       ->  only results/c_no_rival.md|csv (robot alone: slip x capacity)
"""
import itertools
import json
import sys
import time
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import RESULTS, ROOT, cms_seed
from game import AgentGame, Context, best_move
from report import fmt_ci, mean_ci, save_table, wilson
from search import infeasible_reason
from simulator import run_game
from world import World

OUT = RESULTS


def play(ctx, cfg, n, tag, weights, **kw):
    """n seeded games with the given weights. Seeds come from our CMS IDs + tag, so the
    tuning games ('tune-i') and the evaluation games ('game-i') are DIFFERENT (no overfitting)."""
    ctx.weights = dict(weights)
    return [run_game(ctx, cms_seed(f"{tag}-{i}"), cfg, **kw) for i in range(n)]


def wdl(games):
    """Win/draw/loss counts and Wilson 95% intervals as strings."""
    n = len(games)
    oc = Counter(g["outcome"] for g in games)
    out = []
    for k in ("win", "draw", "loss"):
        p, lo, hi = wilson(oc[k], n)
        out.append(f"{oc[k]}/{n} = {100 * p:.0f}% [{100 * lo:.0f}, {100 * hi:.0f}]")
    return out


def score(games):
    """Tuning objective: wins + 0.5*draws, then fewer captures, then lower mean cost (all games,
    incl. capture penalties). Why the tie-breakers: outcomes are dominated by fuel strandings and
    by the +-1000 terminal values (which avoid captures whatever the weights), so W/D/L alone
    cannot separate weight settings; cost shows how efficiently each setting evades."""
    oc = Counter(g["outcome"] for g in games)
    return (oc["win"] + 0.5 * oc["draw"], -sum(g["captures"] for g in games),
            -round(sum(g["cost"] for g in games) / len(games), 1))


def node_counts(ctx, cfg, weights, max_depth):
    """Minimax vs Alpha-Beta (no ordering / our ordering) on REAL game-mode positions, depths 2..max."""
    ctx.weights = dict(weights)
    positions = []
    for i in range(12):
        run_game(ctx, cms_seed(f"nodes-{i}"), cfg, positions=positions)
    positions = list(dict.fromkeys(positions))[:40]                  # distinct, at most 40
    game = AgentGame(ctx)
    rows, plot = [], []
    for d in range(2, max_depth + 1):
        n_mm, n_ab0, n_ab, same, t_mm, t_ab = [], [], [], 0, 0.0, 0.0
        for s in positions:
            t = time.perf_counter(); m_child, m_val, m_nodes = best_move(game, s, d, "minimax"); t_mm += time.perf_counter() - t
            _, v0, n0 = best_move(game, s, d, "alphabeta", order=False)
            t = time.perf_counter(); a_child, a_val, a_nodes = best_move(game, s, d, "alphabeta", order=True); t_ab += time.perf_counter() - t
            n_mm.append(m_nodes); n_ab0.append(n0); n_ab.append(a_nodes)
            same += abs(m_val - a_val) < 1e-9 and abs(m_val - v0) < 1e-9 and m_child == a_child
        mm, ab0, ab = (sum(x) / len(x) for x in (n_mm, n_ab0, n_ab))
        rows.append([d, f"{mm:.0f}", f"{ab0:.0f}", f"{100 * (1 - ab0 / mm):.1f}%", f"{ab:.0f}", f"{100 * (1 - ab / mm):.1f}%",
                     f"{1000 * t_mm / len(positions):.1f}", f"{1000 * t_ab / len(positions):.1f}", f"{same}/{len(positions)}"])
        plot.append((d, mm, ab0, ab))
    save_table("c_node_counts", ["Depth (plies)", "Minimax nodes", "Alpha-Beta (no ordering)", "Saved", "Alpha-Beta (our ordering)",
                                 "Saved", "Minimax ms/move", "Alpha-Beta ms/move", "Same value & move"],
               rows, ctx.w.stamp, f"Part C: node counts (mean over {len(positions)} real game-mode positions)",
               "Depth = plies (one ply = one player's move). Rival depth from the instance = "
               f"{ctx.w.params['adversary_search_depth']}.")
    fig, ax = plt.subplots(figsize=(7, 4.3))
    ax.semilogy([p[0] for p in plot], [p[1] for p in plot], "o-", label="Minimax")
    ax.semilogy([p[0] for p in plot], [p[2] for p in plot], "s-", label="Alpha-Beta, no ordering")
    ax.semilogy([p[0] for p in plot], [p[3] for p in plot], "^-", label="Alpha-Beta, our ordering")
    ax.set_xlabel("search depth (plies)"); ax.set_ylabel("nodes per decision (mean, log)"); ax.legend()
    ax.set_title("Minimax vs Alpha-Beta on real game positions")
    fig.text(0.5, -0.03, ctx.w.stamp, ha="center", fontsize=7)
    fig.savefig(OUT / "c_node_counts.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


ZERO_GRID = list(itertools.product((0.0, 1.0, 2.0, 4.0), (0.0, 1.0, 3.0), (0.0, 1.0), (None,)))
# Project Task 1 fix: every weight strictly positive, so all 5 features are used.
POSITIVE_GRID = list(itertools.product((0.25, 0.5, 1.0), (0.25, 0.5, 1.0), (0.5, 1.0, 2.0), (1.0, 2.0)))


def tune(ctx, cfg, base, n_games, grid=None, name="c_weight_tuning", save_json=True):
    """Grid search over the weights that matter most in game mode (chase, fuel, escape, and cargo when the grid
    gives it); progress stays fixed (it mainly matters when the chaser is far, where A* drives).
    Tuning games use a RELENTLESS chaser (sight 99). Why: the weights only act in game mode; with
    the normal sight-7 chaser an encounter happens in only ~4 turns per game, so every weight
    setting scored the same. A chaser that always hunts puts the evaluation function to work.
    grid = (chase, fuel, escape, cargo-or-None) tuples; the default is the original OEL grid (zeros allowed)."""
    grid = ZERO_GRID if grid is None else grid
    with_cargo = any(g[3] is not None for g in grid)
    tune_cfg = {**cfg, "chaser_sight": 99}
    rows, best = [], None
    for chase, fuel, escape, cargo in grid:
        wts = {**base, "chase": chase, "fuel": fuel, "escape": escape, **({"cargo": cargo} if cargo is not None else {})}
        games = play(ctx, tune_cfg, n_games, "tune", wts)
        sc = score(games)
        rows.append([chase, fuel, escape, *([cargo] if with_cargo else []), Counter(g["outcome"] for g in games)["win"],
                     Counter(g["outcome"] for g in games)["draw"], -sc[1], -sc[2], sc[0]])
        if best is None or sc > best[0]:
            best = (sc, wts)
        print(f"  tune chase={chase} fuel={fuel} escape={escape} cargo={cargo}: score {sc}")
    rows.sort(key=lambda r: (-r[-1], r[-3], r[-2]))
    head = ["w_chase", "w_fuel", "w_escape"] + (["w_cargo"] if with_cargo else [])
    fixed = f"w_progress={base['progress']}" + ("" if with_cargo else f", w_cargo={base['cargo']}")
    save_table(name, head + ["Wins", "Draws", "Captures", "Mean cost", "Score (W + D/2)"],
               rows, ctx.w.stamp, f"Part C: weight grid search ({n_games} tuning games per setting, seeds 'tune-i', relentless chaser)",
               f"Fixed: {fixed}. Best = first row.")
    if save_json:
        (OUT / "c_tuned_weights.json").write_text(json.dumps({"weights": best[1], "stamp": ctx.w.stamp}, indent=2),
                                                  encoding="utf-8")
    return best[1]


def summary_row(label, games):
    """W/D/L + means with CIs for one agent configuration."""
    fin = [g for g in games if g["outcome"] != "loss"]
    return [label, *wdl(games), fmt_ci([g["captures"] for g in games], 2),
            fmt_ci([g["cost"] for g in fin]) if len(fin) > 1 else "-",
            fmt_ci([g["game_turns"] for g in games]), dict(Counter(g["reason"] for g in games if g["reason"]))]


def final_games(ctx, cfg, base, tuned, n):
    """n evaluation games (seeds 'game-i') per agent: tuned Alpha-Beta, hand-picked Alpha-Beta,
    deterministic plan (no reserve), and plan-only (ignores the chaser)."""
    configs = [("Alpha-Beta, tuned weights", tuned, {}), ("Alpha-Beta, hand-picked weights", base, {}),
               ("Alpha-Beta, tuned, NO fuel reserve", tuned, {"cfg": {**cfg, "fuel_reserve": 0}}),
               ("Plan-only (ignores chaser)", tuned, {"mode": "plan_only"})]
    rows, all_games = [], {}
    for label, wts, extra in configs:
        c = extra.pop("cfg", cfg)
        games = play(ctx, c, n, "game", wts, **extra)
        all_games[label] = games
        rows.append(summary_row(label, games))
        print(f"  {label}: done")
    save_table("c_games", ["Agent", "Win [95% CI]", "Draw [95% CI]", "Loss [95% CI]", "Captures/game", "Cost (finished games)",
                           "Game-mode turns/game", "Loss reasons"],
               rows, ctx.w.stamp, f"Part C: {n} games per agent vs the chaser (seeds 'game-i', Wilson 95% CIs)",
               "Win = all delivered, never caught. Draw = all delivered, caught 1-2 times (+30 cost each). "
               "Loss = caught 3 times, out of fuel / stranded, or 250-turn limit.")
    return all_games


def slip_analysis(ctx, cfg, tuned, n, slips=(0.0, 0.18, 0.3, 0.5)):
    """Replanning statistics vs slip probability. What we measure: how often replanning triggers,
    the extra cost/fuel it causes vs the deterministic optimum, and how many captures/strandings
    the deterministic assumption leads to."""
    rows = []
    for p in slips:
        games = play(ctx, cfg, n, "game", tuned, slip=p)
        fin = [g for g in games if g["outcome"] != "loss"]
        caps = sum(g["captures"] for g in games)
        rows.append([p, *wdl(games)[:1], fmt_ci([g["slips"] for g in games]), fmt_ci([g["slip_replans"] for g in games]),
                     fmt_ci([g["evade_replans"] for g in games]),
                     fmt_ci([g["extra_cost"] for g in fin]) if len(fin) > 1 else "-",
                     fmt_ci([g["extra_fuel"] for g in fin]) if len(fin) > 1 else "-",
                     sum("strand" in (g["reason"] or "") or "fuel" in (g["reason"] or "") for g in games),
                     f"{sum(g['slip_captures'] for g in games)}/{caps}"])
        print(f"  slip {p}: done")
    save_table("c_slip_replanning", ["Slip p", "Win [95% CI]", "Slips/game", "Slip replans/game", "Other replans/game",
                                     "Extra cost vs plan (finished)", "Extra fuel vs plan (finished)", "Fuel failures",
                                     "Captures within 2 turns of a slip"],
               rows, ctx.w.stamp, f"Part C: slip and replanning ({n} games per slip value, tuned Alpha-Beta agent)",
               "Plans (A*, Minimax, Alpha-Beta) assume every move succeeds; the simulator slips sideways with prob. p. "
               "Extra cost excludes capture penalties; plan = deterministic optimum (cost 268).")


def rival_upgrade(ctx, cfg, tuned, n):
    """Balance table: no rival vs the smart chaser (config.yaml game.rival_upgrade: near-route lair, patrol, memory,
    cut-off, anti-loop), each against tuned Alpha-Beta and plan-only on the same seeds 'game-i'.
    Back-and-forth = longest run of turns in which the positions just alternate."""
    rivals = [("No rival", {**cfg, "rival_type": "none"}), ("Chaser (smart)", {**cfg, **cfg["rival_upgrade"]})]
    rows = []
    for rival, rcfg in rivals:
        for label, mode in (("Alpha-Beta, tuned", "alphabeta"), ("Plan-only", "plan_only")):
            games = play(ctx, rcfg, n, "game", tuned, mode=mode)
            bf = [g["back_and_forth"] for g in games]
            rows.append([rival, label, *wdl(games), fmt_ci([g["captures"] for g in games], 2),
                         fmt_ci([g["near_turns"] for g in games]), dict(Counter(g["reason"] for g in games if g["reason"])),
                         f"{sum(bf) / n:.1f} (max {max(bf)})", sum(g["reason"] == "turn limit" for g in games),
                         "-" if rcfg["rival_type"] == "none" else f"{sum(g['rival_moves'] == 0 for g in games)}/{n}"])
            print(f"  {rival} / {label}: done", flush=True)
    up = ", ".join(f"{k}={v}" for k, v in cfg["rival_upgrade"].items())
    save_table("c_rival_upgrade", ["Rival", "Agent", "Win [95% CI]", "Draw [95% CI]", "Loss [95% CI]", "Captures/game",
                                   "Game-mode turns/game", "Loss reasons", "Back-and-forth turns (mean longest run, max)",
                                   "Turn-limit losses", "Games where the rival never moved"],
               rows, ctx.w.stamp, f"Part C: no rival vs chaser (smart) ({n} games per row, seeds 'game-i', "
               f"slip {ctx.w.slip}, Wilson 95% CIs)",
               f"Chaser (smart) = {up}. Anti-loop: penalty {cfg['repeat_penalty']}, {cfg['loop_repeats']}-fold repetition -> "
               f"{cfg['commit_turns']}-turn detour; the chaser does not mirror. Chaser depth "
               f"{ctx.w.params['adversary_search_depth']} (Alpha-Beta) within {cfg['trigger_distance']} moves, road/grass only, "
               f"sight {cfg['chaser_sight']}. Game-mode turns = turns with the chaser within the trigger distance.")


def no_rival(w, cfg, tuned, n, slips=(0.0, 0.18, 0.30), capacities=(140, 170, 200)):
    """The robot alone (rival_type none): how much of the failure rate is uncertainty (slip + Heavy Cargo fuel)
    rather than the rival or the search? Same seeds 'game-i' as every Part C table; one Context per capacity."""
    rows = []
    for capy in capacities:
        wc = World({**w.params, "fuel_capacity": capy})
        ctx = Context(wc, tuned, cfg["window_radius"], cfg["chaser_terrain"])
        for p in slips:
            games = play(ctx, {**cfg, "rival_type": "none"}, n, "game", tuned, slip=p)
            fin = [g for g in games if g["outcome"] != "loss"]
            rows.append([p, capy, wdl(games)[0], wdl(games)[2], dict(Counter(g["reason"] for g in games if g["reason"])),
                         fmt_ci([g["slips"] for g in games]), fmt_ci([g["fuel_end"] for g in fin]) if len(fin) > 1 else "-",
                         fmt_ci([g["extra_cost"] for g in fin]) if len(fin) > 1 else "-",
                         fmt_ci([g["delivered"] for g in games])])
            print(f"  no rival: capacity {capy}, slip {p}: done", flush=True)
    save_table("c_no_rival", ["Slip p", "Fuel capacity", "Win [95% CI]", "Loss [95% CI]", "Loss reasons", "Slips/game",
                              "Fuel left (finished)", "Extra cost vs plan (finished)", "Parcels delivered/game"],
               rows, w.stamp, f"Part C: the robot WITHOUT a rival ({n} games per row, seeds 'game-i', tuned A* replanning)",
               "No chaser, no game search, no captures: only slip, fuel + charging stations, one-way streets, Heavy Cargo and "
               "replanning after every slip (with the fuel-reserve rule). Plan = deterministic optimum for that capacity.")

def main(quick=False):
    w = World()
    cfg = w.params["game"]
    depth = cfg["agent_depth"] or w.params["adversary_search_depth"]
    cfg = {**cfg, "agent_depth": depth}
    print(w.stamp)
    msg = infeasible_reason(w)
    if msg:
        print(msg)
        return
    ctx = Context(w, cfg["weights"], cfg["window_radius"], cfg["chaser_terrain"])
    base = cfg["weights"]
    saved = ROOT / "results" / "smart_chaser" / "c_tuned_weights.json"      # tuned by part_c_smart.py
    tuned = json.loads(saved.read_text(encoding="utf-8"))["weights"] if saved.exists() else base
    n = 10 if quick else cfg["n_games"]
    rival_upgrade(ctx, cfg, tuned, n)
    no_rival(w, cfg, tuned, n)


if __name__ == "__main__":
    main(quick="--quick" in sys.argv)
