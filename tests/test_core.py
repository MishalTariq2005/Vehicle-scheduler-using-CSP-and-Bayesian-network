"""Smallest checks that fail if the core logic breaks. Run:  python tests/test_core.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from heuristics import Heuristics          # noqa: E402
from search import DeliveryProblem, astar, ucs, bfs, ids   # noqa: E402
from config import load_params             # noqa: E402
from world import World, move_allowed      # noqa: E402


def base_world():
    """The ORIGINAL instance (config.yaml overrides ignored): the checks test the code, not a live change."""
    return World(load_params(apply_overrides=False))


def test_rules():
    """One-way: against the arrow is illegal, sideways is legal. Heavy Cargo: burn = 1 + onboard."""
    ow = {(5, 4): "E"}
    assert not move_allowed((5, 4), (5, 3), "W", ow)       # leaving westward against an E arrow
    assert not move_allowed((5, 5), (5, 4), "W", ow)       # entering westward against an E arrow
    assert move_allowed((4, 4), (5, 4), "S", ow)           # side entry is fine
    w = base_world()
    assert w.burn(5) == 6 and w.burn(0) == 1


def test_astar_optimal_and_valid():
    """A* (ours) must match UCS cost, and its plan must respect fuel and deliver every stop."""
    w = base_world()
    p = DeliveryProblem(w)
    a, u = astar(p, Heuristics(p).ours), ucs(p)
    assert a["cost"] == u["cost"], (a["cost"], u["cost"])
    assert p.is_goal(a["path"][-1]) and min(s[2] for s in a["path"]) >= 0


def test_small_problem_all_agree():
    """On a one-stop problem BFS and IDS find the same number of moves."""
    w = base_world()
    p = DeliveryProblem(w, stops=[w.stops[0]])
    assert bfs(p)["moves"] == ids(p)["moves"]


def test_alphabeta_equals_minimax():
    """Alpha-Beta (with and without ordering) must return Minimax's value and move."""
    from game import AgentGame, Context, best_move
    w = base_world()
    g = w.params["game"]
    ctx = Context(w, g["weights"], g["window_radius"], g["chaser_terrain"])
    s = ((13, 13), (11, 15), frozenset(), 100)            # chaser close to stop S5
    for d in (2, 3, 4):
        m = best_move(AgentGame(ctx), s, d, "minimax")
        for order in (False, True):
            a = best_move(AgentGame(ctx), s, d, "alphabeta", order=order)
            assert a[:2] == m[:2] and a[2] <= m[2], (d, order, a, m)


def game_context():
    """World + game Context for the ORIGINAL instance, and its game settings from config.yaml."""
    from game import Context
    w = base_world()
    g = w.params["game"]
    return Context(w, g["weights"], g["window_radius"], g["chaser_terrain"]), g


def test_smart_lair_reaches_route():
    """near_route lair: on an island from which the rival can reach (next to) our A* planned route."""
    import numpy as np
    from simulator import choose_lair, plan_from
    ctx, _ = game_context()
    w = ctx.w
    route = [s[0] for s in plan_from(ctx, w.start, frozenset(), w.capacity)]
    for seed in range(5):
        lair = choose_lair(ctx, np.random.default_rng(seed), "near_route", route)
        assert min(ctx.chase_dist(r, lair) for r in route) < 99, lair
        assert ctx.dist_to[w.start][lair] >= 8


def test_smart_chaser_moves():
    """The smart chaser takes part: it moves in every UI seed 0-9 (a random-lair chaser often never moved)."""
    from simulator import run_game
    ctx, g = game_context()
    smart = {**g, **g["rival_upgrade"]}
    for seed in range(10):
        assert run_game(ctx, seed + 1000, smart)["rival_moves"] > 0, seed


def test_no_livelock():
    """Smart chaser with anti-loop: UI seeds 0-9 (1000-1009) never have more than 4 back-and-forth turns in a row and no
    game ends by the turn limit. Without anti-loop seed 5 had 15 and a turn limit."""
    from simulator import run_game
    ctx, g = game_context()
    for cfg in ({**g, **g["rival_upgrade"]},):
        for seed in range(1000, 1010):
            st = run_game(ctx, seed, cfg)
            assert st["back_and_forth"] <= 4 and st["reason"] != "turn limit", (cfg["rival_type"], seed, st["back_and_forth"])


def test_no_rival():
    """rival_type none: no chaser on the grid, no game search, no captures; the log still has SENSE/REASON/ACT."""
    from simulator import run_game
    ctx, g = game_context()
    st = run_game(ctx, 1005, {**g, "rival_type": "none"})
    assert all(f["c"] is None for f in st["frames"]) and st["captures"] == 0 and st["game_turns"] == 0
    assert {e[1] for e in st["events"]} == {"SENSE", "REASON", "ACT"}


def test_map_validation():
    """Map editor rules (ui_core.validate_map): the instance map is valid; obstacles, the start, cells outside the grid,
    duplicates, stop+station on one cell and one-way-unreachable cells are rejected; too little fuel gives the minimum
    capacity that works."""
    import ui_core
    w = base_world()
    stops, stations = [list(s) for s in w.stops], [list(s) for s in w.params["charging_stations"]]
    ok = lambda **kw: ui_core.validate_map({"stops": kw.get("stops", stops), "stations": kw.get("stations", stations),
                                            "capacity": kw.get("capacity", w.capacity)})
    assert ok() == {"errors": [], "min_capacity": None}
    obstacle = next([r, c] for r in range(w.n) for c in range(w.n) if w.grid[r][c] < 0)
    for bad, word in ((stops + [obstacle], "obstacle"), (stops + [list(w.start)], "start"), (stops + [[w.n, 0]], "outside"),
                      (stops + [stops[0]], "twice"), (stops + [stations[0]], "both")):
        assert any(word in e for e in ok(stops=bad)["errors"]), word
    assert ok(stops=[])["errors"]
    reach = ui_core._reach_from(w, w.start)
    back = w.steps_to(w.start)
    one_way_only = [[r, c] for r in range(w.n) for c in range(w.n)
                    if w.grid[r][c] >= 0 and ((r, c) in reach) != ((r, c) in back)]
    if one_way_only:                                       # a cell you can enter but not leave (or vice versa)
        assert any("both ways" in e for e in ok(stops=stops[:-1] + [one_way_only[0]])["errors"])
    res = ok(capacity=100)
    assert res["errors"] and "117" in res["min_capacity"]


def test_no_rival_ui_trace():
    """No-rival game through the UI back end: no lair, no island, no captures, and the same game as run_game with
    rival_type none (same seed 0 + 1000: identical slips and outcome)."""
    import ui_core
    from simulator import run_game
    alone = ui_core.run_game_trace({"seed": 0, **ui_core.rival_preset("none", base_world().params["game"])})
    ctx, g = game_context()
    direct = run_game(ctx, 1000, {**g, "rival_type": "none"})
    assert alone["lair"] is None and alone["island"] == [] and alone["captures"] == 0
    assert alone["slips"] == direct["slips"] and alone["outcome"] == direct["outcome"]


if __name__ == "__main__":
    for t in (test_rules, test_astar_optimal_and_valid, test_small_problem_all_agree, test_alphabeta_equals_minimax,
              test_smart_lair_reaches_route, test_smart_chaser_moves, test_no_livelock,
              test_no_rival, test_map_validation, test_no_rival_ui_trace):
        t()
        print("ok", t.__name__)
