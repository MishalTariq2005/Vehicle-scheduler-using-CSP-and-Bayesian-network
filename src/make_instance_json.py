"""Phase 0: run the instructor's generator, derive twist parameters deterministically from our
CMS IDs, verify the instance is still solvable, and save instance.json + the grid .npy.

Run:  python src/make_instance_json.py
"""
import json
from collections import deque

import numpy as np

from config import ROOT, cms_seed, members
from oel_instance import make_instance, make_project_extension, stamp
from world import neighbors


def directed_reach(grid, start, one_way):
    """All cells reachable from start under the one-way rule (plain BFS).
    Why: one-way streets make the graph directed, so 'A reaches B' no longer implies 'B reaches A'."""
    seen, q = {start}, deque([start])
    while q:
        for nxt, _ in neighbors(grid, q.popleft(), one_way):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return seen


def keys_strongly_connected(grid, keys, one_way):
    """True if every key cell can reach every other key cell (go there AND get back out).
    Why: start reaching each key and each key reaching start is enough, because any
    key->key trip can go via start."""
    start = keys[0]
    if not set(keys) <= directed_reach(grid, start, one_way):
        return False
    return all(start in directed_reach(grid, k, one_way) for k in keys[1:])


def road_runs(grid, min_len=3):
    """Maximal straight horizontal/vertical runs of road cells (terrain 0), length >= min_len.
    Why: one-way streets should look like real streets (corridors), not random single cells."""
    n, runs = len(grid), []
    for axis in ("H", "V"):
        for i in range(n):
            line = [grid[i][j] if axis == "H" else grid[j][i] for j in range(n)]
            j = 0
            while j < n:
                if line[j] != 0:
                    j += 1
                    continue
                k = j
                while k < n and line[k] == 0:
                    k += 1
                if k - j >= min_len:
                    runs.append([(i, x) if axis == "H" else (x, i) for x in range(j, k)] + [axis])
                j = k
    return runs


def fuel_feasible(grid, start, stops, stations, capacity, one_way, heavy_cargo=True):
    """Can all stops be delivered without running dry? Search over (cell, delivered-mask)
    keeping only the MOST fuel seen for each pair.
    Why: with the same position and deliveries, more fuel is never worse (dominance), so we
    don't need fuel as a separate state dimension just to answer yes/no -> tiny, fast check.
    Rules: burn = 1 + parcels on board (counted before the move); entering a station refuels
    to full; entering a stop delivers its parcel; fuel must never go below 0."""
    stop_idx = {s: i for i, s in enumerate(stops)}
    full = (1 << len(stops)) - 1
    station_set = set(stations)
    best = {(start, 0): capacity}
    q = deque([(start, 0)])
    while q:
        cell, mask = q.popleft()
        fuel = best[(cell, mask)]
        if mask == full:
            return True
        onboard = len(stops) - bin(mask).count("1")
        burn = 1 + onboard if heavy_cargo else 1
        if fuel < burn:
            continue
        for nxt, _ in neighbors(grid, cell, one_way):
            f = capacity if nxt in station_set else fuel - burn
            m = mask | (1 << stop_idx[nxt]) if nxt in stop_idx else mask
            if f > best.get((nxt, m), -1):
                best[(nxt, m)] = f
                q.append((nxt, m))
    return False


def main():
    """Build instance.json. Why each step is deterministic: the instructor must be able to
    regenerate exactly the same twists from our CMS IDs."""
    mem = members()
    inst, grid_np = make_instance([cms for _, cms in mem])
    np.save(ROOT / f"grid_{inst['instance_id']}.npy", grid_np)
    grid = grid_np.tolist()
    start = tuple(inst["start"])
    stops = [tuple(s) for s in inst["delivery_stops"]]
    rng = np.random.default_rng(cms_seed("twists"))

    # --- Twist 1: charging stations on free cells (not start / stops) ---
    taken = {start, *stops}
    free = [tuple(map(int, p)) for p in np.argwhere(grid_np >= 0) if tuple(map(int, p)) not in taken]
    n_st = int(rng.integers(3, 5))                           # 3 or 4 stations
    stations = [free[i] for i in rng.choice(len(free), n_st, replace=False)]

    # --- Twist 2: one-way corridors; keep a corridor only if all key cells stay mutually reachable ---
    keys = [start, *stops, *stations]
    runs = road_runs(grid)
    order = rng.permutation(len(runs))
    target = int(rng.integers(4, 7))                         # aim for 4-6 one-way streets
    one_way, accepted, rejected = {}, 0, 0
    for idx in order:
        run, axis = runs[idx][:-1], runs[idx][-1]
        if any(c in one_way for c in run):
            continue
        d = rng.choice(["E", "W"] if axis == "H" else ["N", "S"])
        trial = {**one_way, **{c: str(d) for c in run}}
        if keys_strongly_connected(grid, keys, trial):
            one_way = trial
            accepted += 1
            if accepted == target:
                break
        else:
            rejected += 1

    # --- Twist 1 (cont.): capacity drawn from a range, but never below 1.2 x the minimum feasible.
    # Why 1.2: with slip 0.18 the real route is longer than planned, so a zero-margin tank would
    # fail almost every simulated run; 20% keeps fuel binding but survivable.
    drawn_capacity = int(rng.integers(60, 91))
    min_cap = next(c for c in range(1, 1000)
                   if fuel_feasible(grid, start, stops, stations, c, one_way))
    capacity = max(drawn_capacity, round(1.2 * min_cap))
    assert fuel_feasible(grid, start, stops, stations, capacity, one_way)

    inst.update({
        "charging_stations": [list(s) for s in stations],
        "fuel_capacity": capacity,
        "one_way_cells": [[r, c, d] for (r, c), d in sorted(one_way.items())],
        "third_twist": "heavy_cargo",
        # Semester project settings (fleet, CSP, Bayesian network, disruptions), straight from the
        # instructor's generator (`python oel_instance.py --project ...`). They use a different slice
        # of the same hash, so the OEL values above are unchanged.
        "project_extension": make_project_extension([cms for _, cms in mem]),
        "twist_derivation": {
            "seed_tag": "twists", "capacity_drawn": drawn_capacity,
            "min_feasible_capacity": min_cap, "one_way_streets": accepted,
            "one_way_corridors_rejected": rejected,
        },
    })
    with open(ROOT / "instance.json", "w", encoding="utf-8") as f:
        json.dump(inst, f, indent=2)
    print(stamp(mem))
    print(json.dumps({k: inst[k] for k in ("instance_id", "charging_stations", "fuel_capacity", "twist_derivation")}, indent=2))
    print(f"one-way cells: {len(one_way)}")


if __name__ == "__main__":
    main()
