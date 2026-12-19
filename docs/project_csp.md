# Project Task 2: Fleet scheduling as a CSP

Stamp: Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Code: `src/fleet.py` (settings, L, parcels), `src/csp.py` (model + 3 solvers), `src/project_csp.py` (experiments).
Run: `python src/project_csp.py` → `results/project/csp_methods.md`, `csp_days.md`, `schedule_day.md|csv`.

## 1. Data

- **Fleet:** from the instance. V1 [standard, fragile], V2 and V3 [standard, fragile, hazmat], V4 [standard, hazmat],
  V5 [standard]. Capacity 4, 8 slots, 1 charging bay. **Depot** = the OEL start cell (2, 18).
- **Parcels** (`fleet.make_parcels`, seeded by `cms_seed("parcels-day-k")` / `("parcels-stress")`):
  - **Cell:** a random free cell that can be reached from the depot **and** can drive back to it under the one-way streets
    (261 of 273 free cells qualify).
  - **Class (DECIDE):** 60% standard, the remaining 40% split equally over the special classes (20% fragile, 20% hazmat).
    Why: each special class is carried by only 3 of 5 vehicles, so capability is a real constraint, while 60% standard parcels
    keep the instance solvable. Our daily instance has 25 standard, 8 fragile and 14 hazmat parcels; the stress test has
    82 / 27 / 30.
  - **Window:** 2 slots wide, [s, s+1] with s uniform in 0..6.

## 2. Slot length L (DECIDE)

**L = 1.2 × the farthest depot round trip on our map = round(1.2 × 255) = 306 cost units.**
- Every parcel can be delivered on its own in one slot.
- The 20% margin is the same rule we used for the fuel capacity (1.2 × the minimum).
- Several parcels in one trip must then be close together, which is what constraint (d) is about.
- The median round trip is 163, so a trip can serve about 2–4 nearby parcels.
- Overridable: `config.yaml → project: slot_length`.

## 3. The CSP

**Variables.**
- For each parcel i: **P_i = (vehicle, slot)**.
- For each vehicle v: **R_v = its recharging slot** (DECIDE, see (e)).

**Domains.** P_i = {(v, t) : t inside i's window, v can carry i's class}, so (a) and (b) are removed up front (node
consistency). R_v = {0, …, 7}.

| # | Constraint | Scope | How it is checked |
|---|---|---|---|
| (a) | The slot is inside the parcel's window | unary P_i | domain filtering |
| (b) | Special classes only on capable vehicles | unary P_i | domain filtering |
| (c) | At most 4 parcels per (vehicle, slot), i.e. one trip per slot | all P_i with the same value | count |
| (d) | The trip depot → its parcels → depot (best order, exact over all ≤ 4! orders) costs ≤ L | same group | `api.cost` (one-way and closure aware) |
| (e) | At most `charging_bays` (= 1) vehicles recharge in the same slot, and a vehicle does not deliver in its recharge slot | all R_v; R_v with P_i | count / compare |
| (f) | **Heavy Cargo twist:** the trip is fuel-feasible from a full tank (less a 20% safety margin) with burn = 1 + parcels on board, refuelling at stations | same group | burn bound, else `api.plan(check_only=True)` |

**DECIDE: how the depot limit works.**
- If every trip needed the depot bay, only 8 trips would fit in a day: 32 parcel places for 47 parcels. That is impossible.
- So, as you suggested:
  - vehicles **load between slots without blocking the depot**;
  - "using the depot" means a **recharging slot**, in which the vehicle does not deliver;
  - each vehicle needs **exactly one recharging slot per day** (the fuel twist: the vehicles only top up at stations on the
    road).
- With 1 bay the 5 vehicles need 5 different slots, which leaves 5 × 7 × 4 = **140 parcel places** for 47 parcels (and for
  139 in the stress test, which is 99% full).
- A vehicle that breaks down for the rest of the day needs no recharge slot (it is in the workshop).

**DECIDE: (f) with a 20% margin.**
- The trip must be fuel-feasible with tank / 1.2 = 116 instead of 140.
- Why: without the margin a packed trip was feasible on paper but stranded after a few slips (slip 0.18, up to 5 fuel per
  move with 4 parcels on board). This is the same lesson as the OEL fuel reserve.

**Speed tricks** (the trip checks are called hundreds of thousands of times):
- Tours and fuel answers are cached per set of cells.
- (f) first tries one concrete route (the best order with fewest-moves legs). Only if that route would run dry does it run the
  exact fuel search.
- The exact search is a most-fuel-first (Dijkstra-like) version of the OEL dominance check: ~10× faster, and it gives the same
  answer (tested).

## 4. Solvers (all from scratch, `src/csp.py`)

- **Plain backtracking** (baseline). Static order: recharge variables, then parcels by id; values in domain order. Each value
  is checked only against the variables already assigned. Budget: 10⁶ assignments or 60 s.
- **Backtracking + MRV + forward checking.**
  - MRV picks the variable with the fewest values left; ties go to the highest degree (most unassigned variables sharing a
    constraint).
  - After each assignment, forward checking removes every now-inconsistent value from the neighbours' domains; an empty
    domain means backtrack at once.
  - **Value order (DECIDE): least-loaded (vehicle, slot) first, ties by cheapest insertion.**
    - Why: a half-empty trip leaves room for later parcels and slack for slips and delays.
    - We measured it in the control tower: packing trips full first (cheapest insertion only) stranded 13 trips on a day,
      against 4 for the greedy baseline.
  - When rescheduling, every variable tries its previous value first, so a disruption moves as few parcels as possible.
- **Min-conflicts.**
  - Greedy start: each variable takes its least-conflicting value.
  - Then repeat: pick a random conflicted variable and move it to its least-conflicting value (random tie-break).
  - Up to 20,000 steps × 5 seeded restarts; the best assignment is kept.
  - If it does not reach 0, the number of conflicts left is reported.

## 5. Results (`results/project/csp_methods.md`, `csp_days.md`)

| Instance | Method | Solved | Assignments tried | Backtracks | Runtime |
|---|---|---|---|---|---|
| Daily (47) | Backtracking + MRV + FC | yes | 52 | 0 | 0.45 s |
| Daily (47) | Plain backtracking | yes | 52 | 0 | 0.11 s |
| Daily (47) | Min-conflicts | yes | 52 | – | 0.34 s |
| Stress (139) | Backtracking + MRV + FC | no (60 s budget) | 433,232 | 433,100 | 60 s |
| Stress (139) | Plain backtracking | no (10⁶ budget) | 1,000,001 | 999,921 | 9.4 s |
| Stress (139) | **Min-conflicts** | **7 conflicts left** | 100,720 | – | 58 s |

(52 assignments = 47 parcels + 5 recharge slots: no backtracking at all.)

Over **10 seeded daily instances** (`csp_days.md`), MRV + FC and min-conflicts each solve 10/10 with 52 assignments. Plain
backtracking solves 9/10; on one day it hit the 10⁶ budget (100,047 ± 226,204 assignments on average).

The day-0 schedule is in `schedule_day.md` / `.csv`. Every trip is ≤ L (the longest is 289), every vehicle has its own
recharge slot, and the load is spread: 1–2 parcels per trip, never 4. That is the least-loaded value order at work.

## 6. When each method works better

- **Loose problems (the daily instance, 47 parcels in 140 places).** Every method succeeds at once. Plain backtracking is even
  the fastest (0.11 s), because it skips forward checking's work on every neighbour. But plain backtracking is **brittle**: one
  of 10 days sent it into a dead end that it only found deep in the tree (it hit the 10⁶ budget). MRV + FC never needed a
  single backtrack in 10 days, because forward checking sees a dead end as soon as a domain empties.
- **Tight problems (the stress test, 139 parcels in 140 places).** Systematic search drowns: 433k assignments in 60 s and
  nowhere near a solution, because there are up to about 10¹³⁹ combinations (≤ 10 values for each of 139 parcels) and a mistake made early is only found much later.
  **Min-conflicts** repairs a complete schedule and got to 7 violated constraints (trips just over L, in our development runs) in under
  a minute. It cannot prove that no solution exists; with 139 parcels in 140 places plus the travel-time rule, the stress
  instance may well have none. Neither backtracking solver could settle that within its budget either.
- **Rule of thumb:** MRV + FC for instances that fit comfortably, when a guaranteed valid answer (or a proof that there is
  none) is needed; min-conflicts for big, nearly full instances, when "the best schedule we can find, and what is wrong with
  it" is useful. The control tower uses MRV + FC first, falls back to min-conflicts, and defers whatever is still in conflict.
