"""Project Task 3: delivery risk with a Bayesian network.

Network (6 binary nodes):
    Weather ─────────────┐
    RushHour ──► Congestion ──► Delay ◄── VehicleCondition
    PublicEvent ─┘              ▲
    Weather ────────────────────┘
Congestion -> Delay <- VehicleCondition is a v-structure, so explaining away can be shown:
P(Congestion=high | Delay) drops once we also learn the vehicle is in bad condition.

TrueWorld = the hidden "real city" (its CPTs are NOT used by the planner). We run it many times, learn every CPT by counting
(Laplace smoothing), and the planner only ever uses the learned network.
Rejection sampling is written from scratch; pgmpy is used only to build the network and for exact inference (VE).
"""
import math
import random
import time
from functools import lru_cache

import numpy as np

import api
from config import cms_seed

NODES = ["Weather", "RushHour", "PublicEvent", "VehicleCondition", "Congestion", "Delay"]
STATES = {"Weather": ["clear", "rain"], "RushHour": ["no", "yes"], "PublicEvent": ["no", "yes"],
          "VehicleCondition": ["good", "bad"], "Congestion": ["low", "high"], "Delay": ["no", "yes"]}
PARENTS = {"Weather": [], "RushHour": [], "PublicEvent": [], "VehicleCondition": [],
           "Congestion": ["Weather", "RushHour", "PublicEvent"], "Delay": ["Congestion", "VehicleCondition", "Weather"]}
SEGMENTS = ["north", "east", "south", "west"]      # the road_closure disruption targets a segment by index


def noisy_or(leak, causes):
    """P(effect) = 1 - (1 - leak) * prod(1 - p_i) over the active causes. Why noisy-OR for the hidden world: each cause
    can produce the effect on its own, which is how congestion and delays behave in a city."""
    q = 1 - leak
    for p in causes:
        q *= 1 - p
    return 1 - q


# ================================================================ the hidden true world
class TrueWorld:
    """The real city, with hidden probabilities that depend on our map:
    - weather is drawn once per day (rain with p_rain);
    - rush hour = a rush slot (config: project.rush_slots) AND a road cell (main roads jam, grass/mud lanes do not);
    - a public event takes place on some days, around a seeded centre cell; cells within event_radius are affected;
    - each vehicle has its own (hidden) chance of being in bad condition on a day.
    Why map-dependent: the learned P(RushHour) and P(PublicEvent) then reflect OUR city's road share and event zone."""

    P_RAIN, P_EVENT_DAY = 0.3, 0.4
    CONGESTION = {"leak": 0.08, "rain": 0.25, "rush": 0.45, "event": 0.70}
    DELAY = {"leak": 0.04, "congestion": 0.55, "bad_vehicle": 0.45, "rain": 0.15}

    def __init__(self, s, world=None):
        self.s, self.w = s, world or api.default_world()
        rng = np.random.default_rng(cms_seed("risk-world"))
        self.cells = [(r, c) for r in range(self.w.n) for c in range(self.w.n) if self.w.grid[r][c] >= 0]
        self.rush_slots = set(s.get("rush_slots", [1, 2, 5, 6]))
        self.radius = s.get("event_radius", 3)
        # the event is downtown (within n/4 of the grid centre) and 2 x radius away from the depot. Why: an event at the
        # depot would touch every trip (routing could not avoid it); one in a corner would touch almost none.
        mid, n = (self.w.n - 1) / 2, self.w.n
        town = [c for c in self.cells if abs(c[0] - mid) + abs(c[1] - mid) <= n / 4
                and abs(c[0] - s["depot"][0]) + abs(c[1] - s["depot"][1]) > 2 * self.radius]
        self.event_centre = town[int(rng.integers(len(town)))]
        self.p_bad = {v["id"]: float(rng.uniform(0.05, 0.35)) for v in s["vehicles"]}

    def rush_cell(self, cell):
        return self.w.grid[cell[0]][cell[1]] == 0                    # terrain 0 = road

    def event_cell(self, cell):
        return abs(cell[0] - self.event_centre[0]) + abs(cell[1] - self.event_centre[1]) <= self.radius

    def sample_day(self, rng):
        """Weather, whether the event is on, and each vehicle's condition, for one day."""
        return {"rain": rng.random() < self.P_RAIN, "event_on": rng.random() < self.P_EVENT_DAY,
                "bad": {v: rng.random() < p for v, p in self.p_bad.items()}}

    def conditions(self, day, cells, slot, vehicle):
        """Observable causes for a trip over `cells` in `slot`: rush hour if most of the cells are rush-zone roads in a rush
        slot; public event if any cell is in the event zone while the event is on."""
        cells = list(cells)
        rush = slot in self.rush_slots and sum(map(self.rush_cell, cells)) * 2 > len(cells)
        event = day["event_on"] and any(map(self.event_cell, cells))
        return {"Weather": "rain" if day["rain"] else "clear", "RushHour": "yes" if rush else "no",
                "PublicEvent": "yes" if event else "no", "VehicleCondition": "bad" if day["bad"][vehicle] else "good"}

    def outcome(self, ev, rng):
        """Sample Congestion and Delay from the HIDDEN noisy-OR tables."""
        k, d = self.CONGESTION, self.DELAY
        rain = ev["Weather"] == "rain"
        pc = noisy_or(k["leak"], [k["rain"]] * rain + [k["rush"]] * (ev["RushHour"] == "yes") + [k["event"]] * (ev["PublicEvent"] == "yes"))
        cong = rng.random() < pc
        pd = noisy_or(d["leak"], [d["congestion"]] * cong + [d["bad_vehicle"]] * (ev["VehicleCondition"] == "bad") + [d["rain"]] * rain)
        return {"Congestion": "high" if cong else "low", "Delay": "yes" if rng.random() < pd else "no"}

    def simulate(self, n, tag="bn-data"):
        """n independent runs: a random day, slot, vehicle and location (one cell, i.e. one delivery stop)."""
        rng = random.Random(cms_seed(tag))
        vids = [v["id"] for v in self.s["vehicles"]]
        free = [c for c in self.cells if c != self.s["depot"]]
        rows = []
        for _ in range(n):
            day = self.sample_day(rng)
            ev = self.conditions(day, [rng.choice(free)], rng.randrange(self.s["horizon_slots"]), rng.choice(vids))
            rows.append({**ev, **self.outcome(ev, rng)})
        return rows


# ================================================================ learning by counting
def learn_cpts(rows, alpha=1):
    """CPT[node][parent_states] = [P(state_0), P(state_1)], estimated by counting with Laplace smoothing (+alpha).
    Why smoothing: a parent combination that is rare (e.g. rain + rush + event) would otherwise get 0/0 or a hard 0/1."""
    cpts = {}
    for node in NODES:
        par = PARENTS[node]
        table = {}
        for combo in _combos(par):
            match = [r for r in rows if all(r[p] == v for p, v in zip(par, combo))]
            counts = [sum(r[node] == st for r in match) + alpha for st in STATES[node]]
            table[combo] = [c / sum(counts) for c in counts]
            table[combo + ("n",)] = len(match)
        cpts[node] = table
    return cpts


def _combos(par):
    out = [()]
    for p in par:
        out = [c + (st,) for c in out for st in STATES[p]]
    return out


# ================================================================ pgmpy: build + exact inference (VE)
def build_network(cpts):
    """pgmpy network with our learned tables. Column order: the LAST parent changes fastest (pgmpy convention)."""
    import warnings
    warnings.filterwarnings("ignore", category=FutureWarning, module="pgmpy")
    try:
        from pgmpy.models import DiscreteBayesianNetwork as BN
    except ImportError:                                   # older pgmpy
        from pgmpy.models import BayesianNetwork as BN
    from pgmpy.factors.discrete import TabularCPD
    model = BN([(p, n) for n in NODES for p in PARENTS[n]])
    for node in NODES:
        par = PARENTS[node]
        cols = [cpts[node][c] for c in _combos(par)]
        values = [[col[i] for col in cols] for i in range(len(STATES[node]))]
        model.add_cpds(TabularCPD(node, 2, values, evidence=par or None, evidence_card=[2] * len(par) or None,
                                  state_names={x: STATES[x] for x in [node] + par}))
    assert model.check_model()
    return model


class Exact:
    """Exact queries with pgmpy VariableElimination, cached per (target, evidence)."""

    def __init__(self, model):
        from pgmpy.inference import VariableElimination
        self.ve = VariableElimination(model)
        self._cache = {}

    def p(self, target, state, evidence=None):
        key = (target, state, tuple(sorted((evidence or {}).items())))
        if key not in self._cache:
            f = self.ve.query([target], evidence=evidence or None, show_progress=False)
            self._cache[key] = float(f.values[f.state_names[target].index(state)])
        return self._cache[key]


# ================================================================ rejection sampling (from scratch)
def prior_sample(cpts, rng):
    """One full sample, nodes in topological order (NODES is already topological)."""
    x = {}
    for node in NODES:
        probs = cpts[node][tuple(x[p] for p in PARENTS[node])]
        x[node] = STATES[node][0] if rng.random() < probs[0] else STATES[node][1]
    return x


def rejection_sampling(cpts, query, evidence, n, seed=0):
    """Estimate P(query_var = query_state | evidence) by drawing n prior samples and keeping only those that agree with
    the evidence. Returns (estimate, accepted, runtime_s). Why it is slow for rare evidence: every rejected sample is
    wasted work, so the accepted count (not n) sets the accuracy."""
    var, state = query
    rng = random.Random(seed)
    t0 = time.perf_counter()
    hit = acc = 0
    for _ in range(n):
        x = prior_sample(cpts, rng)
        if all(x[k] == v for k, v in evidence.items()):
            acc += 1
            hit += x[var] == state
    return (hit / acc if acc else math.nan), acc, time.perf_counter() - t0


# ================================================================ risk on the map
class RiskMap:
    """P(delay) per cell and slot from the LEARNED network, and the risk-aware cost grid c' = c (1 + lambda P).
    Evidence per cell: RushHour (rush slot and a road cell), PublicEvent (event on and inside the event zone),
    Weather if known. VehicleCondition is left unobserved (summed out), since a road's risk is the same for every vehicle."""

    def __init__(self, exact, truth, s, world=None):
        self.exact, self.truth, self.s = exact, truth, s
        self.w = world or api.default_world()
        self.lam = s["risk_lambda"]

    def evidence(self, cell, slot, weather=None, event_on=True):
        ev = {"RushHour": "yes" if slot in self.truth.rush_slots and self.truth.rush_cell(cell) else "no",
              "PublicEvent": "yes" if event_on and self.truth.event_cell(cell) else "no"}
        if weather:
            ev["Weather"] = weather
        return ev

    def p_cell(self, cell, slot, weather=None, event_on=True):
        return self.exact.p("Delay", "yes", self.evidence(cell, slot, weather, event_on))

    def grid(self, slot, weather=None, event_on=True):
        """n x n array of P(delay); NaN on obstacles."""
        out = np.full((self.w.n, self.w.n), np.nan)
        for r in range(self.w.n):
            for c in range(self.w.n):
                if self.w.grid[r][c] >= 0:
                    out[r, c] = self.p_cell((r, c), slot, weather, event_on)
        return out

    def costs(self, slot, weather=None, event_on=True):
        """Risk-aware cost grid c' = c * (1 + lambda * P(delay)); inf stays inf on obstacles."""
        base = np.array(self.w.cost, dtype=float)
        p = np.nan_to_num(self.grid(slot, weather, event_on))
        return base * (1 + self.lam * p)

    def segment_risk(self, seg, slot, weather=None, event_on=True):
        """Mean P(delay) over every free cell of a named segment's area. Why the whole area, not only its roads: rush hour
        hits every road cell alike, so the road share and the event zone are what make one corridor riskier than another."""
        cells = segment_area(seg, self.w)
        return float(np.mean([self.p_cell(c, slot, weather, event_on) for c in cells])) if cells else math.nan


@lru_cache(maxsize=None)
def _segments(n):
    """4 triangles cut by the grid's diagonals around the centre: north (top), east (right), south (bottom), west (left).
    Why triangles: every cell belongs to exactly one corridor and each has the same size, whatever the grid size."""
    mid = (n - 1) / 2
    out = {name: [] for name in SEGMENTS}
    for r in range(n):
        for c in range(n):
            dr, dc = r - mid, c - mid
            if -dr >= abs(dc):
                out["north"].append((r, c))
            elif dr >= abs(dc):
                out["south"].append((r, c))
            elif dc > 0:
                out["east"].append((r, c))
            else:
                out["west"].append((r, c))
    return out


def segment_cells(seg, world=None):
    """Road cells of a segment (by name or index 0..3). A road closure blocks these, except the depot and stations."""
    w = world or api.default_world()
    name = SEGMENTS[seg] if isinstance(seg, int) else seg
    return [(r, c) for r, c in _segments(w.n)[name] if w.grid[r][c] == 0]


def segment_area(seg, world=None):
    """Every free cell in a segment's triangle (used for the segment's risk)."""
    w = world or api.default_world()
    name = SEGMENTS[seg] if isinstance(seg, int) else seg
    return [(r, c) for r, c in _segments(w.n)[name] if w.grid[r][c] >= 0]


def segment_of(cell, world=None):
    w = world or api.default_world()
    return next(name for name, cells in _segments(w.n).items() if tuple(cell) in cells)


def closure_cells(seg, s, world=None):
    """Cells blocked when segment `seg` is closed: its road cells minus the depot and the charging stations
    (closing those would end the day for every vehicle, which is not what a road closure means)."""
    w = world or api.default_world()
    return frozenset(c for c in segment_cells(seg, w) if c != s["depot"] and c not in w.stations)
