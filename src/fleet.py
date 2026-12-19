"""Project Task 2 data: fleet settings, slot length L and the seeded parcel generator.

Run:  python src/fleet.py   ->  prints the settings and a summary of the daily and stress-test instances
"""
import math

import numpy as np

import api
from config import cms_seed, load_params


def settings(params=None):
    """All project values in one dict: the instance's project_extension (+ config.yaml project_overrides) and our design
    knobs (config.yaml project:). Why one place: the instructor may change any value at the viva."""
    p = params or load_params()
    ext, knobs = dict(p["project_extension"]), dict(p.get("project") or {})
    s = {**ext, **knobs}
    s["depot"] = tuple(knobs.get("depot") or p["start"])
    s["classes"] = ["standard"] + list(ext["special_parcel_classes"])
    s["vehicles"] = [{"id": i + 1, "caps": frozenset(c)} for i, c in enumerate(ext["vehicle_capabilities"][:ext["fleet_size"]])]
    return s


def reachable_cells(depot, world=None, blocked=()):
    """Free cells that can be reached FROM the depot and that can drive back TO it (one-way streets).
    Why both ways: every trip is depot -> parcels -> depot."""
    w = world or api.default_world()
    out = []
    for r in range(w.n):
        for c in range(w.n):
            cell = (r, c)
            if w.grid[r][c] >= 0 and cell != depot and cell not in blocked:
                if api.cost(depot, cell, world=world, blocked=blocked) < math.inf and \
                        api.cost(cell, depot, world=world, blocked=blocked) < math.inf:
                    out.append(cell)
    return out


def slot_length(s, world=None):
    """Slot length L in cost units. Default = slot_margin x the farthest depot round trip on our map, rounded.
    Why: every single parcel can then be delivered in one slot, and the 20% margin is the same rule we used for the
    fuel capacity (1.2 x minimum). Several parcels in one trip must then be close together, which is the point of (d)."""
    if s.get("slot_length"):
        return float(s["slot_length"])
    depot = s["depot"]
    far = max(api.cost(depot, c, world=world) + api.cost(c, depot, world=world) for c in reachable_cells(depot, world))
    return float(round(s.get("slot_margin", 1.2) * far))


def class_probs(s):
    """standard_share for 'standard', the rest split equally over the special classes."""
    share = s.get("standard_share", 0.6)
    k = len(s["classes"]) - 1
    return [share] + [(1 - share) / k] * k


def make_parcels(n, tag, s, world=None, first_slot=0, id_prefix="P"):
    """n seeded parcels: a delivery cell (reachable both ways), a class, and a window of time_window_width_slots slots
    inside first_slot..horizon-1. Why seeded by tag: the daily instance, the stress test and every simulated day get
    their own reproducible stream (cms_seed(tag))."""
    rng = np.random.default_rng(cms_seed(tag))
    cells = reachable_cells(s["depot"], world)
    width, horizon = s["time_window_width_slots"], s["horizon_slots"]
    probs = class_probs(s)
    out = []
    for i in range(n):
        lo = int(rng.integers(first_slot, max(first_slot, horizon - width) + 1))
        out.append({"id": f"{id_prefix}{i + 1:03d}", "cell": cells[int(rng.integers(len(cells)))],
                    "cls": s["classes"][int(rng.choice(len(probs), p=probs))],
                    "window": (lo, min(horizon - 1, lo + width - 1))})
    return out


def daily_instance(s, world=None, day=0):
    """The daily instance (parcels_per_day). Day 0 is the instance used for the Task 2 tables."""
    return make_parcels(s["parcels_per_day"], f"parcels-day-{day}", s, world)


def stress_instance(s, world=None):
    """The stress-test instance (stress_test_parcels)."""
    return make_parcels(s["stress_test_parcels"], "parcels-stress", s, world)


if __name__ == "__main__":
    prm = load_params()
    st = settings(prm)
    print(prm["stamp"])
    print("depot", st["depot"], "| vehicles", [(v["id"], sorted(v["caps"])) for v in st["vehicles"]])
    print("slot length L =", slot_length(st))
    for name, ps in (("daily", daily_instance(st)), ("stress", stress_instance(st))):
        from collections import Counter
        print(name, len(ps), Counter(p["cls"] for p in ps), Counter(p["window"] for p in ps))
