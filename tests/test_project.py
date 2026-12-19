"""Self-checks for the semester project. Run:  python tests/test_project.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import api                                  # noqa: E402
from config import load_params              # noqa: E402
from world import World                     # noqa: E402


def base_world():
    """The ORIGINAL instance (config.yaml overrides ignored): the checks test the code, not a live change."""
    return World(load_params(apply_overrides=False))


def test_api_plan_matches_oel():
    """api.plan with A* on the instance's stops gives the OEL optimum (268), and the route is legal."""
    w = base_world()
    r = api.plan(w.start, w.stops, world=w)
    assert r["status"] == "ok" and r["cost"] == 268, r["cost"]
    assert all(b in {nb for nb, _ in w.moves(a)} for a, b in zip(r["route"], r["route"][1:]))


def test_api_cost_one_way_and_blocked():
    """cost() respects one-way streets (both directions along a corridor differ) and blocked cells."""
    w = base_world()
    a, b = (5, 3), (5, 6)                    # row-5 corridor runs East
    assert api.cost(a, b, world=w) < api.cost(b, a, world=w)
    blocked = {(5, 4)}
    r = api.plan(a, [b], blocked=blocked, world=w)
    assert r["status"] == "ok" and (5, 4) not in r["route"]
    assert api.cost(a, b, blocked=blocked, world=w) >= api.cost(a, b, world=w)


def test_api_risk_costs_and_end():
    """Higher per-cell costs never make a route cheaper, and `end` returns the route to the depot."""
    w = base_world()
    risky = np.array(w.cost) * 1.5
    goal = w.stops[1]
    assert api.cost(w.start, goal, costs=risky, world=w) >= api.cost(w.start, goal, world=w)
    r = api.plan(w.start, [goal], end=w.start, world=w)
    assert r["route"][0] == w.start and r["route"][-1] == w.start and goal in r["route"]
    assert r["cost"] == api.cost(w.start, goal, world=w) + api.cost(goal, w.start, world=w)


def test_api_trip_heuristic_and_fuel_check():
    """Depot round trips: A* with the return-leg heuristic gives the UCS cost, and the fast fuel check agrees with the
    OEL fuel_feasible (on feasible and infeasible trips)."""
    import random
    import fleet
    import search
    w = base_world()
    s = fleet.settings(load_params(apply_overrides=False))
    cells = fleet.reachable_cells(s["depot"], w)
    rng = random.Random(7)
    for k in range(6):
        goals = rng.sample(cells, 3)
        p = api._EndProblem(w, s["depot"], start=s["depot"], stops=goals)
        u = search.ucs(p)
        a = api.plan(s["depot"], goals, end=s["depot"], world=w)
        if u["status"] == "ok":
            assert a["cost"] == u["cost"], (goals, a["cost"], u["cost"])
        else:
            assert a["status"] != "ok"
        for cap in (40, 140):
            q = api._EndProblem(w, s["depot"], start=s["depot"], stops=goals, capacity=cap)
            assert search.fuel_feasible(q) == api.fuel_feasible_fast(q)


def _csp_setup(n=None):
    import fleet
    s = fleet.settings(load_params(apply_overrides=False))
    parcels = fleet.daily_instance(s)
    return s, fleet.slot_length(s), parcels[:n] if n else parcels


def test_csp_mrv_fc_daily_valid():
    """MRV+FC solves the daily instance, and the schedule satisfies every constraint (a)-(f), checked directly."""
    import csp
    s, L, parcels = _csp_setup()
    m = csp.FleetCSP(parcels, s, L)
    r = csp.mrv_fc(m)
    assert r["status"] == "solved" and r["violations"] == [], r["violations"]
    A = r["assignment"]
    caps = {v["id"]: v["caps"] for v in s["vehicles"]}
    groups, rech = {}, {}
    for var, val in A.items():
        if isinstance(var, tuple):
            rech[var[1]] = val
            continue
        p, (v, t) = parcels[var], val
        assert p["window"][0] <= t <= p["window"][1]                         # (a)
        assert p["cls"] in caps[v]                                           # (b)
        groups.setdefault((v, t), []).append(p["cell"])
    for (v, t), cells in groups.items():
        assert len(cells) <= s["vehicle_capacity"]                           # (c)
        assert m.tour(cells)[0] <= L                                         # (d)
        assert m.fuel_ok(cells)                                              # (f)
        assert rech[v] != t                                                  # (e) no delivery in the recharge slot
    assert len(rech) == len(s["vehicles"]) and max(list(rech.values()).count(t) for t in rech.values()) <= s["charging_bays"]
    broken = dict(A)
    i = next(k for k in A if not isinstance(k, tuple))
    broken[i] = (A[i][0], (parcels[i]["window"][1] + 1) % s["horizon_slots"])
    assert any(x.startswith("(a)") for x in m.violations(broken))            # the checker really catches a violation


def test_min_conflicts_small():
    """Min-conflicts reaches 0 conflicts on a small instance (12 parcels), and its schedule is valid."""
    import csp
    s, L, parcels = _csp_setup(12)
    m = csp.FleetCSP(parcels, s, L)
    r = csp.min_conflicts(m, max_steps=2000, restarts=3, seed=1)
    assert r["conflicts"] == 0 and r["violations"] == [], r["violations"]


def test_reschedule_after_each_disruption():
    """After rush_parcel, road_closure and a vehicle breakdown (from the disruption slot on, past slots fixed), the
    rescheduled plan is valid and uses no past slot."""
    import control_tower as ct
    import csp
    import fleet
    import risk
    s, L, parcels = _csp_setup()
    base = csp.mrv_fc(csp.FleetCSP(parcels, s, L))["assignment"]
    for kind, slot in (("rush_parcel", 3), ("road_closure", 5), ("vehicle_breakdown", 2)):
        fixed = {var[1]: t for var, t in base.items() if isinstance(var, tuple) and t < slot}    # recharges already done
        todo = [p for i, p in enumerate(parcels) if base[i][1] >= slot]
        blocked, unavailable = frozenset(), set()
        if kind == "rush_parcel":
            todo += fleet.make_parcels(4, "test-rush", s, first_slot=slot, id_prefix="R")
        elif kind == "road_closure":
            blocked = risk.closure_cells(3, s)
            todo = [p for p in todo if p["cell"] not in blocked]
        else:
            unavailable = {(4, t) for t in range(slot, s["horizon_slots"])}
        assign, rech, deferred, _, _ = ct.csp_schedule(todo, s, L, blocked, slot, fixed, unavailable)
        kept = [p for p in todo if p["id"] in assign]
        m = csp.FleetCSP(kept, s, L, blocked=blocked, min_slot=slot, fixed_rech=fixed, unavailable=unavailable,
                         late_ok=[p["id"] for p in kept if p["window"][1] < slot])
        A = {i: assign[p["id"]] for i, p in enumerate(kept)}
        A.update({("R", v): t for v, t in rech.items()})
        assert m.violations(A) == [], (kind, m.violations(A))
        assert all(t >= slot and (v, t) not in unavailable for v, t in assign.values()), kind
        assert len(kept) + len(deferred) == len(todo), kind


def test_bn_cpts_and_rejection_sampling():
    """Every learned CPT row sums to 1, explaining away holds, rejection sampling at 100k is within 0.02 of exact,
    and risk-aware costs are never below the base costs."""
    import numpy as np
    import project_risk
    import risk
    tw, cpts, exact, rm, s, _ = project_risk.build(load_params(apply_overrides=False), 3000)
    for node in risk.NODES:
        for combo, probs in cpts[node].items():
            if combo and combo[-1] == "n":
                continue
            assert abs(sum(probs) - 1) < 1e-9
    assert exact.p("Congestion", "high", {"Delay": "yes", "VehicleCondition": "bad"}) < exact.p("Congestion", "high", {"Delay": "yes"})
    ev = {"Weather": "rain", "RushHour": "yes"}
    est, acc, _ = risk.rejection_sampling(cpts, ("Delay", "yes"), ev, 100_000, seed=3)
    assert abs(est - exact.p("Delay", "yes", ev)) < 0.02 and acc > 1000
    base = np.array(rm.w.cost, dtype=float)
    for slot in range(s["horizon_slots"]):
        for wx in (None, "rain"):
            c = rm.costs(slot, wx, True)
            free = np.isfinite(base)
            assert (c[free] >= base[free]).all() and (c[free] <= base[free] * (1 + s["risk_lambda"])).all()


TESTS = [test_api_plan_matches_oel, test_api_cost_one_way_and_blocked, test_api_risk_costs_and_end,
         test_api_trip_heuristic_and_fuel_check, test_csp_mrv_fc_daily_valid, test_min_conflicts_small,
         test_reschedule_after_each_disruption, test_bn_cpts_and_rejection_sampling]

if __name__ == "__main__":
    print(load_params()["stamp"])
    for t in TESTS:
        t()
        print("ok", t.__name__)
