"""Project Task 2: fleet scheduling as a CSP, with from-scratch solvers.

Variables
  - one per parcel i: value (vehicle, slot)
  - one per vehicle v: R_v = its recharging slot (the slot it spends in the depot's charging bay, not delivering)
Constraints (docs/project_csp.md has the table)
  (a) slot inside the parcel's time window             unary -> removed from the domain up front
  (b) parcel class supported by the vehicle            unary -> removed from the domain up front
  (c) at most `vehicle_capacity` parcels per (vehicle, slot)   (one trip per slot)
  (d) the trip depot -> parcels -> depot (best order) costs <= L, measured with api.cost
  (e) at most `charging_bays` vehicles recharge in the same slot, and a vehicle does not deliver in its recharge slot
  (f) Heavy Cargo: the trip is fuel-feasible from a full tank with burn = 1 + parcels on board (api.plan, check_only)
Solvers: plain backtracking, backtracking + MRV (degree tie-break) + forward checking, min-conflicts.
"""
import itertools
import math
import random
import sys
import time
from collections import Counter, defaultdict

import api

sys.setrecursionlimit(10000)


class Budget(Exception):
    """Raised to stop a search when its assignment or time budget is used up."""


class FleetCSP:
    """The model: domains, constraint checks and a cached trip checker shared by every solver.

    fixed:       {parcel index: (v, s)} assignments that may not change (past slots, when rescheduling)
    fixed_rech:  {vehicle: slot} recharge slots that may not change
    min_slot:    first slot that may still be used by a free variable (rescheduling keeps past slots fixed)
    unavailable: {(v, s)} pairs that cannot be used (e.g. vehicle broke down from slot s on)
    late_ok:     parcel ids whose window has already passed: any slot >= min_slot is allowed (they will be late)
    Why one class: every solver must see exactly the same constraints, so the comparison is fair."""

    def __init__(self, parcels, s, L, world=None, blocked=(), fixed=None, fixed_rech=None, min_slot=0,
                 unavailable=(), late_ok=()):
        self.parcels, self.s, self.L, self.world = parcels, s, L, world
        self.w = world or api.default_world()
        # (f) plans with tank / slot_margin. Why: the same 20% margin as the fuel capacity and L; slips (0.18) burn extra
        # fuel under Heavy Cargo, and a trip planned on the full tank strands after a few slips.
        self.tank = self.w.capacity if self.w.capacity >= 10 ** 9 else int(self.w.capacity / s.get("slot_margin", 1.2))
        self.blocked = frozenset(blocked)
        self.depot = s["depot"]
        self.cap, self.bays, self.H = s["vehicle_capacity"], s["charging_bays"], s["horizon_slots"]
        self.vids = [v["id"] for v in s["vehicles"]]
        self.caps = {v["id"]: v["caps"] for v in s["vehicles"]}
        self.fixed, self.fixed_rech = dict(fixed or {}), dict(fixed_rech or {})
        self.min_slot, self.unavailable, self.late_ok = min_slot, set(unavailable), set(late_ok)
        self._tour, self._fuel, self._steps = {}, {}, {}
        self.domains = {}
        for i, p in enumerate(parcels):
            if i in self.fixed:
                self.domains[i] = [self.fixed[i]]
                continue
            lo, hi = p["window"]
            if p["id"] in self.late_ok:
                lo, hi = self.min_slot, self.H - 1
            slots = range(max(lo, self.min_slot), hi + 1)
            self.domains[i] = [(v, t) for t in slots for v in self.vids
                               if p["cls"] in self.caps[v] and (v, t) not in self.unavailable]       # (a) and (b)
        # a vehicle out of service for the rest of the day needs no recharge slot (it is in the workshop)
        self.out_of_service = {v for v in self.vids if v not in self.fixed_rech
                               and all((v, t) in self.unavailable for t in range(self.min_slot, self.H))}
        for v in self.vids:
            if v in self.out_of_service:
                continue
            self.domains[("R", v)] = [self.fixed_rech[v]] if v in self.fixed_rech else \
                [t for t in range(self.min_slot, self.H) if (v, t) not in self.unavailable]
        self.variables = list(self.domains)

    # ------------------------------------------------------------ trip constraints (d) and (f)
    def tour(self, cells):
        """(cost, order) of the cheapest depot -> cells -> depot tour, exact over all orders (<= 6 stops), else
        nearest neighbour. Costs come from api.cost (one-way aware, road closure aware). Cached per set of cells."""
        key = frozenset(cells)
        if key not in self._tour:
            d = lambda a, b: api.cost(a, b, blocked=self.blocked, world=self.world)
            cells = sorted(key)
            if not cells:
                best = (0.0, ())
            elif len(cells) <= 6:
                best = min(((d(self.depot, o[0]) + sum(d(a, b) for a, b in zip(o, o[1:])) + d(o[-1], self.depot), o)
                            for o in itertools.permutations(cells)), default=(0.0, ()))
            else:
                order, pos, left = [], self.depot, set(cells)
                while left:
                    nxt = min(left, key=lambda c: d(pos, c))
                    order.append(nxt); left.remove(nxt); pos = nxt
                best = (d(self.depot, order[0]) + sum(d(a, b) for a, b in zip(order, order[1:])) + d(order[-1], self.depot),
                        tuple(order))
            self._tour[key] = best
        return self._tour[key]

    def fuel_ok(self, cells):
        """(f) Heavy Cargo: a route depot -> cells -> depot exists from a full tank (less the safety margin), with burn =
        1 + parcels on board and refuelling at the charging stations. The OEL fuel logic, through api.plan(check_only)."""
        key = frozenset(cells)
        if key not in self._fuel and self._burn_bound(key) <= self.tank:
            self._fuel[key] = True              # the best tour itself never runs dry: no search needed
        if key not in self._fuel:
            self._fuel[key] = api.plan(self.depot, sorted(key), end=self.depot, blocked=self.blocked, world=self.world,
                                       capacity=self.tank, check_only=True)["status"] == "ok"
        return self._fuel[key]

    def _burn_bound(self, key):
        """Fuel burnt by one concrete route: the best tour's visiting order, each leg driven with the fewest moves, Heavy
        Cargo burn 1 + parcels on board per move, no refuelling. That route is legal, so if it fits in a full tank (f)
        holds without a search. Why: the exact check (a fuel search) costs ~50 ms; this settles most trips at once."""
        order = self.tour(key)[1]
        stops, onboard, pos, total = list(order) + [self.depot], len(order), self.depot, 0
        for nxt in stops:
            if nxt not in self._steps:
                self._steps[nxt] = api.view(self.world, None, self.blocked).steps_to(nxt)
            total += self._steps[nxt].get(pos, math.inf) * self.w.burn(onboard)
            pos, onboard = nxt, max(0, onboard - 1)
        return total

    def trip_ok(self, cells):
        """(c) + (d) + (f) for one (vehicle, slot) group of parcel cells."""
        if len(cells) > self.cap:
            return False
        if not cells:
            return True
        return self.tour(cells)[0] <= self.L and self.fuel_ok(cells)

    # ------------------------------------------------------------ consistency with a partial assignment
    def consistent(self, var, val, A, groups, rech):
        """Is var=val consistent with the partial assignment? groups[(v,s)] = parcel indices, rech[v] = slot."""
        if isinstance(var, tuple):                              # recharge variable
            v, t = var[1], val
            if groups.get((v, t)):
                return False                                    # (e) no deliveries in the recharge slot
            return sum(1 for u, x in rech.items() if x == t and u != v) < self.bays       # (e) bay limit
        v, t = val
        if rech.get(v) == t:
            return False
        g = groups.get((v, t), [])
        return self.trip_ok([self.parcels[j]["cell"] for j in g] + [self.parcels[var]["cell"]])

    # ------------------------------------------------------------ full check (tests, C0 and reports)
    def violations(self, A):
        """Every violated constraint of a complete assignment, as readable strings (empty list = valid schedule)."""
        out, groups, rech = [], defaultdict(list), {}
        for var, val in A.items():
            if isinstance(var, tuple):
                rech[var[1]] = val
            else:
                groups[val].append(var)
        for i, p in enumerate(self.parcels):
            if i not in A:
                out.append(f"{p['id']} not scheduled")
                continue
            v, t = A[i]
            lo, hi = p["window"]
            if not (lo <= t <= hi) and p["id"] not in self.late_ok and i not in self.fixed:
                out.append(f"(a) {p['id']} slot {t} outside window {p['window']}")
            if p["cls"] not in self.caps[v]:
                out.append(f"(b) {p['id']} ({p['cls']}) on vehicle {v} {sorted(self.caps[v])}")
        for (v, t), g in groups.items():
            cells = [self.parcels[j]["cell"] for j in g]
            if len(g) > self.cap:
                out.append(f"(c) vehicle {v} slot {t}: {len(g)} parcels > {self.cap}")
                continue
            if self.tour(cells)[0] > self.L:
                out.append(f"(d) vehicle {v} slot {t}: trip {self.tour(cells)[0]:.0f} > L={self.L:.0f}")
            elif not self.fuel_ok(cells):
                out.append(f"(f) vehicle {v} slot {t}: no fuel-feasible trip (Heavy Cargo)")
        for v in self.vids:
            if v in self.out_of_service:
                continue
            if v not in rech:
                out.append(f"(e) vehicle {v} has no recharge slot")
            elif groups.get((v, rech[v])):
                out.append(f"(e) vehicle {v} delivers in its recharge slot {rech[v]}")
        for t, k in Counter(rech.values()).items():
            if k > self.bays:
                out.append(f"(e) {k} vehicles recharge in slot {t} > {self.bays} bay(s)")
        return out

    def schedule(self, A):
        """{(v, s): [parcel indices in tour order]} + {v: recharge slot}, from a complete assignment."""
        groups, rech = defaultdict(list), {}
        for var, val in A.items():
            if isinstance(var, tuple):
                rech[var[1]] = val
            else:
                groups[val].append(var)
        trips = {}
        for key, g in groups.items():
            order = self.tour([self.parcels[j]["cell"] for j in g])[1]
            by_cell = defaultdict(list)
            for j in g:
                by_cell[self.parcels[j]["cell"]].append(j)
            trips[key] = [j for c in order for j in by_cell[c]]
        return trips, rech


def _groups_of(A):
    groups, rech = defaultdict(list), {}
    for var, val in A.items():
        if isinstance(var, tuple):
            rech[var[1]] = val
        else:
            groups[val].append(var)
    return groups, rech


# ================================================================ plain backtracking (baseline)
def backtracking(csp, max_assignments=1_000_000, max_seconds=60):
    """Chronological backtracking: static variable order (recharge variables first, then parcels by id), values in
    domain order, a value is only checked against the variables already assigned (no look-ahead).
    Why recharge first: it is the fairest static order (they constrain whole vehicles); MRV+FC is compared against it."""
    order = [v for v in csp.variables if isinstance(v, tuple)] + [v for v in csp.variables if not isinstance(v, tuple)]
    A, groups, rech = {}, defaultdict(list), {}
    stats = {"assignments": 0, "backtracks": 0}
    t0 = time.perf_counter()

    def assign(var, val):
        A[var] = val
        if isinstance(var, tuple):
            rech[var[1]] = val
        else:
            groups[val].append(var)

    def unassign(var):
        val = A.pop(var)
        if isinstance(var, tuple):
            del rech[var[1]]
        else:
            groups[val].remove(var)

    def rec(k):
        if k == len(order):
            return True
        var = order[k]
        for val in csp.domains[var]:
            if csp.consistent(var, val, A, groups, rech):
                stats["assignments"] += 1
                if stats["assignments"] > max_assignments or time.perf_counter() - t0 > max_seconds:
                    raise Budget
                assign(var, val)
                if rec(k + 1):
                    return True
                unassign(var)
                stats["backtracks"] += 1
        return False

    try:
        ok = rec(0)
        status = "solved" if ok else "no solution"
    except Budget:
        status = "budget hit"
    return _result(csp, A if status == "solved" else None, status, stats, t0)


# ================================================================ backtracking + MRV + forward checking
def mrv_fc(csp, max_assignments=1_000_000, max_seconds=60, prefer=None):
    """Backtracking with MRV (fewest values left; ties -> highest degree), forward checking and a least-loaded value
    order (ties -> cheapest insertion). Forward checking: after every assignment, remove from each unassigned neighbour
    every value that is now inconsistent; an empty domain means backtrack at once.
    Why least-loaded first: it is the 'least constraining value' idea; a half-empty trip leaves room for later parcels
    AND slack for slips and delays on the day. We measured it in the control tower: packing trips first (cheapest
    insertion only) stranded 13 trips on day 0 against 4 for the greedy baseline.
    prefer = {parcel id or ("R", v): value}: when rescheduling, each variable tries its previous value first, so the
    new plan changes as little as possible (drivers and customers keep their slot unless the disruption forces a move)."""
    prefer = prefer or {}
    A, groups, rech = {}, defaultdict(list), {}
    dom = {v: list(d) for v, d in csp.domains.items()}
    stats = {"assignments": 0, "backtracks": 0, "pruned": 0}
    t0 = time.perf_counter()

    def degree(var, counts):
        """Number of other unassigned variables that share a constraint with var (through its values)."""
        if isinstance(var, tuple):
            return sum(counts[(var[1], t)] for t in dom[var]) + sum(1 for u in dom if isinstance(u, tuple) and u not in A)
        return sum(counts[val] for val in dom[var]) + 1

    def select():
        free = [v for v in dom if v not in A]
        k = min(len(dom[v]) for v in free)
        tied = [v for v in free if len(dom[v]) == k]
        if len(tied) == 1:
            return tied[0]
        counts = Counter(val for u in free if not isinstance(u, tuple) for val in dom[u])
        return max(tied, key=lambda v: degree(v, counts))

    def values(var):
        if isinstance(var, tuple):                 # recharge: the slot least wanted by this vehicle's open parcels
            want = Counter(val[1] for u in dom if u not in A and not isinstance(u, tuple) for val in dom[u] if val[0] == var[1])
            return sorted(dom[var], key=lambda t: (t != prefer.get(var), want[t], t))
        cell = csp.parcels[var]["cell"]
        old = prefer.get(csp.parcels[var]["id"])

        def added(val):
            g = [csp.parcels[j]["cell"] for j in groups.get(val, [])]
            return csp.tour(g + [cell])[0] - csp.tour(g)[0] if len(g) < csp.cap else math.inf
        return sorted(dom[var], key=lambda val: (val != old, len(groups.get(val, ())), added(val), val[1], val[0]))

    def forward(var, val):
        """Prune neighbours; return the removed (variable, value) pairs, or None on a wipe-out."""
        removed = []
        if isinstance(var, tuple):
            v, t = var[1], val
            nbrs = [u for u in dom if u not in A and ((not isinstance(u, tuple) and (v, t) in dom[u]) or
                                                     (isinstance(u, tuple) and t in dom[u]))]
        else:
            v, t = val
            nbrs = [u for u in dom if u not in A and ((not isinstance(u, tuple) and val in dom[u]) or u == ("R", v))]
        for u in nbrs:
            keep = [x for x in dom[u] if csp.consistent(u, x, A, groups, rech)]
            gone = [x for x in dom[u] if x not in keep]
            if gone:
                removed += [(u, x) for x in gone]
                dom[u] = keep
            if not keep:
                return removed, False
        return removed, True

    def restore(removed):
        for u, x in removed:
            dom[u].append(x)

    def rec():
        if len(A) == len(dom):
            return True
        var = select()
        for val in values(var):
            if not csp.consistent(var, val, A, groups, rech):
                continue
            stats["assignments"] += 1
            if stats["assignments"] > max_assignments or time.perf_counter() - t0 > max_seconds:
                raise Budget
            A[var] = val
            if isinstance(var, tuple):
                rech[var[1]] = val
            else:
                groups[val].append(var)
            saved = dom[var]
            dom[var] = [val]
            removed, ok = forward(var, val)
            stats["pruned"] += len(removed)
            if ok and rec():
                return True
            restore(removed)
            dom[var] = saved
            del A[var]
            if isinstance(var, tuple):
                del rech[var[1]]
            else:
                groups[val].remove(var)
            stats["backtracks"] += 1
        return False

    try:
        status = "solved" if rec() else "no solution"
    except Budget:
        status = "budget hit"
    return _result(csp, dict(A) if status == "solved" else None, status, stats, t0)


# ================================================================ min-conflicts local search
def conflicts(csp, A):
    """Number of violated constraint instances in a complete assignment (0 = valid schedule).
    Over-capacity counts the extra parcels; an over-long or fuel-infeasible trip counts 1; a parcel in its vehicle's
    recharge slot counts 1; each extra vehicle in a full charging bay counts 1."""
    groups, rech = _groups_of(A)
    n = 0
    for (v, t), g in groups.items():
        cells = [csp.parcels[j]["cell"] for j in g]
        if len(g) > csp.cap:
            n += len(g) - csp.cap + 1
        elif not csp.trip_ok(cells):
            n += 1
        if rech.get(v) == t:
            n += len(g)
    n += sum(max(0, k - csp.bays) for k in Counter(rech.values()).values())
    return n


def _local(csp, A, groups, rech, var):
    """Conflicts that involve var under the current assignment (used to score each candidate value)."""
    val = A[var]
    if isinstance(var, tuple):
        v, t = var[1], val
        return len(groups.get((v, t), [])) + max(0, sum(1 for x in rech.values() if x == t) - csp.bays)
    v, t = val
    g = groups.get(val, [])
    cells = [csp.parcels[j]["cell"] for j in g]
    n = max(0, len(g) - csp.cap) * 2 + (0 if len(g) > csp.cap or csp.trip_ok(cells) else 1)
    return n + (1 if rech.get(v) == t else 0)


def min_conflicts(csp, max_steps=20000, restarts=5, seed=0):
    """Min-conflicts with random restarts. Start from a greedy assignment (each variable takes its least-conflicting
    value in turn), then repeat: pick a random conflicted variable and move it to the value with the fewest conflicts
    (random tie-break). Keeps the best assignment seen over all restarts.
    Why restarts: on a tight instance the search can sit on a plateau; a fresh start is cheaper than waiting."""
    rng = random.Random(seed)
    t0 = time.perf_counter()
    stats = {"assignments": 0, "restarts_used": 0}
    best_A, best_n = None, math.inf
    free = [v for v in csp.variables if len(csp.domains[v]) > 1]          # fixed variables never move
    for r in range(restarts):
        stats["restarts_used"] = r + 1
        A, groups, rech = {}, defaultdict(list), {}

        def put(var, val):
            A[var] = val
            if isinstance(var, tuple):
                rech[var[1]] = val
            else:
                groups[val].append(var)

        def take(var):
            val = A.pop(var)
            if isinstance(var, tuple):
                del rech[var[1]]
            else:
                groups[val].remove(var)

        order = sorted(csp.variables, key=lambda v: (not isinstance(v, tuple), rng.random()))
        for var in order:                               # greedy start
            if not csp.domains[var]:
                continue
            scores = []
            for val in csp.domains[var]:
                put(var, val)
                scores.append((_local(csp, A, groups, rech, var), rng.random(), val))
                take(var)
            put(var, min(scores)[2])
            stats["assignments"] += 1
        n = conflicts(csp, A)
        for _ in range(max_steps):
            if n == 0:
                break
            bad = [v for v in free if v in A and _local(csp, A, groups, rech, v) > 0]
            if not bad:
                break
            var = rng.choice(bad)
            scores = []
            for val in csp.domains[var]:
                take(var)
                put(var, val)
                scores.append((_local(csp, A, groups, rech, var), rng.random(), val))
            take(var)
            put(var, min(scores)[2])
            stats["assignments"] += 1
            n = conflicts(csp, A)
        if n < best_n:
            best_A, best_n = dict(A), n
        if best_n == 0:
            break
    res = _result(csp, best_A, "solved" if best_n == 0 else f"{best_n} conflicts left", stats, t0)
    res["conflicts"] = best_n
    return res


def _result(csp, A, status, stats, t0):
    return {"status": status, "assignment": A, "runtime_s": time.perf_counter() - t0, **stats,
            "violations": csp.violations(A) if A else None}
