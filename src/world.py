"""World model: grid, vectorised cost map, one-way transition rule, fuel/Heavy-Cargo rules."""
from collections import deque

import numpy as np

from config import ROOT, load_params

# Row index grows downward, so North is row - 1.
DIRS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
TERRAIN_ORDER = ["road", "grass", "mud", "ford"]   # grid value 0..3, same order as oel_instance.TERRAINS


def build_cost_map(grid, terrain_cost):
    """Vectorised cost map: cost[r, c] = cost of ENTERING cell (r, c); np.inf for obstacles.
    Why vectorised: one fancy-index lookup into a 4-entry table replaces n*n Python-level
    if/else steps, so NumPy does the loop in C."""
    lut = np.array([terrain_cost[t] for t in TERRAIN_ORDER], dtype=float)
    return np.where(grid >= 0, lut[np.clip(grid, 0, 3)], np.inf)


def build_cost_map_loop(grid, terrain_cost):
    """Pure-Python reference version (same output). Why keep it: Part A asks for a benchmark
    against a loop version, and it doubles as a correctness check for the vectorised one."""
    n = len(grid)
    out = [[0.0] * n for _ in range(n)]
    for r in range(n):
        for c in range(n):
            v = int(grid[r][c])
            out[r][c] = float("inf") if v < 0 else float(terrain_cost[TERRAIN_ORDER[v]])
    return out


def move_allowed(a, b, d, one_way):
    """A move a->b in direction d is illegal if it goes AGAINST the arrow of a or of b.
    Why: like a real one-way street, you can't drive backwards along it, but you may turn
    into or out of it sideways (perpendicular moves stay legal), which keeps the city connected."""
    return one_way.get(a) != OPPOSITE[d] and one_way.get(b) != OPPOSITE[d]


def neighbors(grid, cell, one_way):
    """Yield (next_cell, direction) for every legal 4-connected move from cell.
    Why: this is THE transition model; every planner and check calls it, so the
    one-way rule is enforced in exactly one place."""
    n = len(grid)
    r, c = cell
    for d, (dr, dc) in DIRS.items():
        nr, nc = r + dr, c + dc
        if 0 <= nr < n and 0 <= nc < n and grid[nr][nc] >= 0 and move_allowed(cell, (nr, nc), d, one_way):
            yield (nr, nc), d


class World:
    """Everything the planners need, built once from load_params().
    Why a class: planners, game, simulator and UI all share the same grid/cost/twist settings,
    and twist on/off flags are applied here so no other file has to check them."""

    def __init__(self, params=None):
        p = params or load_params()
        self.params = p
        tw = p["twists_enabled"]
        self.grid_np = np.load(ROOT / f"grid_{p['instance_id']}.npy")
        self.grid = self.grid_np.tolist()                      # lists are faster than NumPy for single-cell reads
        self.n = len(self.grid)
        self.cost = build_cost_map(self.grid_np, p["terrain_cost"]).tolist()
        self.min_cost = min(p["terrain_cost"].values())
        self.start = tuple(p["start"])
        self.stops = [tuple(s) for s in p["delivery_stops"]]
        self.stop_index = {s: i for i, s in enumerate(self.stops)}
        self.fuel_on = tw["fuel"]
        self.heavy_cargo = tw["heavy_cargo"]
        self.capacity = p["fuel_capacity"] if self.fuel_on else 10 ** 9   # "infinite" tank when twist is off
        self.stations = {tuple(s) for s in p["charging_stations"]} if self.fuel_on else set()
        self.one_way = {(r, c): d for r, c, d in p["one_way_cells"]} if tw["one_way"] else {}
        self.slip = p["slip_probability"]
        self.stamp = p["stamp"]

    def moves(self, cell):
        """Legal (next_cell, direction) pairs from cell under the one-way rule."""
        return neighbors(self.grid, cell, self.one_way)

    def burn(self, onboard):
        """Fuel used by one move. Heavy Cargo: 1 + parcels on board (counted BEFORE the move).
        Why: a heavier vehicle burns more; it makes delivery order matter for fuel.
        Takes 'onboard' (not 'delivered') so sub-problems with fewer stops reuse it."""
        if not self.fuel_on:
            return 0
        return 1 + onboard if self.heavy_cargo else 1

    def steps_to(self, target):
        """Fewest moves from every cell to target (BFS on the REVERSED one-way graph).
        Why reversed: one-way streets make 'distance to target' differ from 'distance from target'."""
        rev = {}
        for r in range(self.n):
            for c in range(self.n):
                if self.grid[r][c] >= 0:
                    for nb, _ in self.moves((r, c)):
                        rev.setdefault(nb, []).append((r, c))
        dist, q = {target: 0}, deque([target])
        while q:
            x = q.popleft()
            for p in rev.get(x, []):
                if p not in dist:
                    dist[p] = dist[x] + 1
                    q.append(p)
        return dist


def make_scenarios(world, n=30, tag="scenarios"):
    """n seeded scenarios on OUR map: random start + random stops (same count as the instance),
    keeping our stations, one-way streets and capacity. Only fuel-feasible ones are kept.
    Why: experiments need 30+ different problems, all reproducible from our CMS IDs."""
    from config import cms_seed
    from make_instance_json import fuel_feasible            # local import avoids a circular import
    rng = np.random.default_rng(cms_seed(tag))
    free = [tuple(map(int, p)) for p in np.argwhere(world.grid_np >= 0) if tuple(map(int, p)) not in world.stations]
    out = []
    while len(out) < n:
        pick = rng.choice(len(free), len(world.stops) + 1, replace=False)
        start, stops = free[pick[0]], [free[i] for i in pick[1:]]
        if fuel_feasible(world.grid, start, stops, list(world.stations), world.capacity, world.one_way,
                         world.heavy_cargo and world.fuel_on):
            out.append((start, stops))
    return out


def reflex_agent_demo(world):
    """Part A evidence: a simple reflex rule 'step toward the nearest undelivered stop'.
    Why: shows concretely on our instance that a percept->action rule with no lookahead
    runs out of fuel (it never decides to detour to a charging station)."""
    to = {s: world.steps_to(s) for s in world.stops}
    pos, fuel, done, log = world.start, world.capacity, set(), []
    for step in range(1, 500):
        target = min((s for s in world.stops if s not in done), key=lambda s: to[s][pos])
        burn = world.burn(len(world.stops) - len(done))
        if fuel < burn:
            log.append(f"OUT OF FUEL at {pos} after {step - 1} moves, delivered {len(done)}, heading to {target}")
            break
        pos = min((nb for nb, _ in world.moves(pos)), key=lambda nb: to[target].get(nb, 10 ** 9))
        fuel = world.capacity if pos in world.stations else fuel - burn
        if pos in world.stop_index and pos not in done:
            done.add(pos)
            log.append(f"delivered {pos} after {step} moves, fuel left {fuel}")
            if len(done) == len(world.stops):
                log.append("finished all deliveries")
                break
    return log


if __name__ == "__main__":
    w = World()
    print(w.stamp)
    print("\n".join(reflex_agent_demo(w)))
