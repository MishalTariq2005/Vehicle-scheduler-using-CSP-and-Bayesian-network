# Part B — Route Planning

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

To regenerate everything: `python src/part_b.py`. Tables go to `results/b_*.md|csv`, figures to `results/b_*.png`.
Node counts and costs are deterministic. Runtimes vary by about ±10% between runs.

## B.1 Search formulation

| Element | Definition |
|---|---|
| **State** | `(position, delivered, fuel)`. Position is a cell (r,c). Delivered is a `frozenset` of stop indices. Fuel is an integer from 0 to 140 |
| **Initial state** | `((2,18), ∅, 140)` |
| **Actions** | Move N/S/E/W. A move exists only if the target cell is free, the move is not against a one-way arrow (`world.move_allowed`), and fuel ≥ burn |
| **Transition** | new fuel = 140 if the target cell is a charging station, else fuel − burn, where burn = 1 + (5 − \|delivered\|) (**Heavy Cargo**). Entering a stop adds it to `delivered` |
| **Step cost** | terrain cost of the cell entered (road 2, grass 4, mud 6, ford 9). Fuel does **not** affect cost |
| **Goal test** | `delivered` = all 5 stops (no return to the depot) |

How each twist shows up in this formulation:
- **Fuel:** it is a state variable, and moves that need more fuel than the agent has simply don't exist.
- **One-way streets:** they remove successors.
- **Heavy Cargo:** it changes the transition (burn) through the delivered set, so no extra state variable is needed.

State-space size: 273 cells × 32 delivered-sets × 141 fuel levels ≈ 1.23 M states.

All algorithms share the `DeliveryProblem` interface (`initial_state`, `is_goal`, `successors`) and return
the same result dict: status, path, cost, moves, nodes expanded, runtime and tracemalloc peak memory.
UCS, Greedy, A* and weighted A* are the *same* best-first loop with different priority functions, as in AIMA:
`f = g`, `f = h`, `f = g + h` and `f = g + w·h`.

## B.2 Our heuristic

For a state `s = (p, D, f)`, let `U` be the set of undelivered stops. We precompute `c*(x → y)`, the true cheapest terrain cost
from x to y. It respects one-way streets and is found with a reverse Dijkstra from each stop.

```
h(s) = ∞                                                   if fuel_dead(s)
     = min_{i∈U} c*(p → stop_i)  +  MST(U)                 otherwise   (0 if U = ∅)
```

- `MST(U)` is a minimum spanning tree over the undelivered stops. The edge weight is `min(c*(i→j), c*(j→i))`,
  because one-way streets make the two directions differ. There are only 2⁵ = 32 possible sets U, so each MST is computed once and cached.
- `fuel_dead(s)`: with burn rate `b = 1 + |U|`, if `f < b × (fewest moves from p to the nearest station OR undelivered stop)`,
  the state can never finish. Goal states are never dead.

How it differs from the textbook: textbook heuristics use straight-line or Manhattan distance and know nothing about one-way streets,
fuel or cargo. Ours uses true one-way-aware costs, a spanning-tree bound over *all* remaining stops, and a
Heavy-Cargo-aware fuel feasibility test.

### Admissibility proof

Let π be any legal plan from s to a goal, and let C(π) be its cost. We show `h(s) ≤ C(π)`.

1. **If `fuel_dead(s)`:** until π reaches its first station or undelivered stop, |U| stays the same, so every move burns
   exactly b. That needs at least `m` moves, where m is the fewest moves to the nearest station or stop, so it needs `b·m > f` fuel.
   Every move needs fuel ≥ b, so π cannot exist. The true cost is ∞, and `h = ∞` is still a lower bound.
2. **Otherwise:** π visits every stop in U. Let `u₁, u₂, …, u_k` be the order in which π *first* reaches them.
   - The part of π from p to u₁ costs at least `c*(p → u₁) ≥ min_{i∈U} c*(p → i)`.
   - The part from u_j to u_{j+1} costs at least `c*(u_j → u_{j+1}) ≥ min(c*(u_j→u_{j+1}), c*(u_{j+1}→u_j))`,
     which is the MST edge weight.
   - The edges (u₁,u₂), …, (u_{k−1},u_k) form a path that spans U, and a path is a spanning tree.
     So the sum of their weights is ≥ `MST(U)`.
   - Detours to charging stations and terrain costs (all ≥ 2) only *add* cost. The fuel limit only *removes* plans.
     So the bound still holds.
   - Therefore `C(π) ≥ min_i c*(p → i) + MST(U) = h(s)`. ∎

**Consistency.** We argue it, then test it.
- The first term is a shortest-path distance, so `min_i c*(p→i) ≤ c(p,p') + min_i c*(p'→i)` (triangle inequality).
- When a move delivers stop k, U shrinks to U∖{k}. Then `MST(U) ≤ MST(U∖{k}) + min_{i} w(k,i) ≤ MST(U∖{k}) + min_i c*(k→i)`,
  so h drops by no more than the step cost.
- The fuel term only goes from finite to ∞ along an edge, never from ∞ back to finite (a dead state's successors are dead).

**Empirical test** (`results/b_consistency.md`): we checked every edge among the first 100,000 states reached by BFS from the
start, which is 185,484 edges for our heuristic, and found **0 violations**. The baselines also have 0 violations. Along the
optimal plan, `h ≤ h*` holds at every step (0 violations). The mean ratio h/h* is **0.91** for ours, against 0.19 for Manhattan
and 0.30 for farthest. The figure `results/b_route_fuel.png` (bottom right) shows our h tracking the true remaining cost.

## B.3 Results on our instance (`results/b_main.md`)

Optimal plan: **cost 268, 70 moves**, order **S5 (13,13) → station (14,12) → S1 (17,18) → station (11,12) → S3 → S2 → S4**.
Fuel gets as low as 15. See `results/b_route_fuel.png`.

| Algorithm | Cost | Moves | Nodes expanded | Peak mem (KB) | Gap |
|---|---|---|---|---|---|
| BFS | 306 | 68 | 41,267 | 6,334 | +14.2% (fewest moves ≠ cheapest) |
| DLS (limit 68) | – | – | budget hit (300k) | 151 | – |
| IDS | – | – | budget hit (300k) | 167 | – |
| UCS | 268 | 70 | 57,121 | 16,389 | 0 |
| A* Manhattan×2 | 268 | 70 | 44,290 | 15,854 | 0 |
| A* farthest×2 | 268 | 70 | 37,074 | 10,924 | 0 |
| A* ours, no fuel check | 268 | 70 | 2,933 | 1,002 | 0 |
| **A* ours** | **268** | 70 | **1,691** | **559** | 0 |
| Weighted A* ours w=1.2 | 274 | 72 | 1,675 | 526 | +2.2% |
| Weighted A* ours w=5 | 276 | 70 | 1,952 | 710 | +3.0% |
| Weighted A* Manhattan w=3 | 274 | 68 | 31,379 | 10,037 | +2.2% |
| Greedy ours | 453 | 106 | 1,963 | 680 | +69.0% |

Our heuristic expands **34× fewer nodes than UCS** and **26× fewer than Manhattan**, with 29× less memory than UCS.

### Effect of each twist (`results/b_twist_effect.md`)

| Setting | Optimal cost | Order | Station visits | Min fuel |
|---|---|---|---|---|
| All twists | 268 | S5 → S1 → S3 → S2 → S4 | 2 | 15 |
| Heavy Cargo off | 228 | S1 → S5 → S3 → S2 → S4 | 1 | 110 |
| One-way off | 267 | S5 → S1 → S3 → S2 → S4 | 2 | 15 |
| Fuel off | 228 | S1 → S5 → S3 → S2 → S4 | 0 | – |

**Heavy Cargo changes the plan, not just the cost.** Without it, the cheapest order goes to S1 first. With it, S1 (15 moves away,
burning 6 per move) followed by the long trip west is fuel-infeasible without extra detours. So the planner first drops a parcel at
S5, refuels right next to it at (14,12), and only then goes to S1. The result costs 17.6% more.
One-way streets cost only 1 extra unit here, because our corridors are off the optimal route.

## B.4 30 seeded scenarios (`results/b_scenarios.md`, mean ± 95% CI)

Each scenario has a random start and 5 random stops on our map, seeded from our CMS IDs. Only fuel-feasible scenarios are kept.

| Configuration | Nodes expanded | Cost | Gap vs optimal | Worse plans |
|---|---|---|---|---|
| UCS | 122,163 ± 18,985 | 251.1 ± 27.6 | 0 | 0/30 |
| A* Manhattan×2 | 94,580 ± 15,897 | 251.1 ± 27.6 | 0 | 0/30 |
| A* farthest×2 | 74,642 ± 14,257 | 251.1 ± 27.6 | 0 | 0/30 |
| A* ours, no fuel check | 4,222 ± 1,805 | 251.1 ± 27.6 | 0 | 0/30 |
| **A* ours** | **2,625 ± 1,083** | 251.1 ± 27.6 | 0 | 0/30 |
| Weighted A* ours w=1.2 | 1,911 ± 939 | 251.9 ± 27.6 | 0.31 ± 0.31% | 8/30 |
| Weighted A* ours w=5 | 1,189 ± 815 | 269.1 ± 30.3 | 6.97 ± 2.38% | 28/30 |
| Weighted A* Manhattan w=3 | 76,010 ± 14,797 | 256.6 ± 27.8 | 2.27 ± 0.87% | 23/30 |
| Greedy ours | 1,280 ± 639 | 408.8 ± 55.9 | 64.4 ± 16.6% | 30/30 |

Informedness at the start, h(start)/C* (`results/b_h_quality.md`): ours **0.79 ± 0.04**, farthest 0.17, Manhattan 0.06.
None of the 90 values is above 1.0.

**Fuel-check component (ablation):** it removes 38% of expansions (4,222 → 2,625) at no cost penalty. Its runtime saving is
smaller than its node saving, because the check itself costs a few lookups per node.

## B.5 Inadmissible but faster: weighted A*

`f = g + w·h` with w > 1 is the same as using the inadmissible heuristic `w·h`. A* is then guaranteed to be within a factor w of
optimal, but no longer optimal.
- **On our instance:** w=1.2 returns cost **274 vs 268 (+2.2%)**. With Manhattan, w=3 expands 29% fewer nodes
  (31,379 vs 44,290) and returns **274 (+2.2%)**.
- **Over 30 scenarios:** w=5 expands 55% fewer nodes than A* ours (1,189 vs 2,625) but returns a worse plan in 28/30 scenarios,
  with an average gap of 7.0%. Greedy (w → ∞) is about 2× faster but 64% worse.
- **Why the gain is small on our own instance:** our h is already close to h* (0.91 along the plan). Multiplying it by w mostly
  breaks ties differently instead of pruning more. The weaker the heuristic, the more weighting helps, and the bigger the
  "faster but worse" trade-off.

## B.6 IDS under a memory limit vs A* (`results/b_ids_vs_astar.md`, `.png`)

**Avoiding revisits on the current path.** DLS is a recursive tree search that keeps *only* the current path. Full states never
repeat exactly, because fuel keeps dropping. So we skip a child if the current path already holds the same
(position, delivered) **with at least as much fuel**. Coming back to a place with the same deliveries and no more fuel can never
help, while coming back with *more* fuel (after a station) can, so that is allowed. This rule is safe because it only removes
dominated paths.

Single-stop sub-problems of growing depth (seeded):

| Depth | IDS nodes | IDS without cycle check | A* Manhattan: states stored | A* Manhattan, limit 300 states | UCS, limit 300 | IDS states stored |
|---|---|---|---|---|---|---|
| 8 | 320 | 2,092 | 29 | ok | ok | 9 |
| 10 | 2,347 | 44,580 | 136 | ok | **fails** | 11 |
| 12 | 5,560 | 167,253 | 219 | ok | **fails** | 13 |
| 14 | 7,917 | budget hit | 384 | **fails** | **fails** | 15 |
| 18 | 185,362 | budget hit | 1,001 | **fails** | **fails** | 19 |

What this shows:
- **Memory:** IDS stores only depth + 1 states (about 60–90 KB including recursion overhead). A* and UCS store every generated
  state. Under a 300-state memory limit, UCS fails from depth 10 and A* with Manhattan from depth 14, while IDS still finishes.
- **Time:** IDS pays for this with exponential re-expansion (185k nodes at depth 18). On the full 5-stop problem (70 moves) it
  hits the 300k node budget, as does DLS with limit 68. A* with our heuristic solves the full problem storing 2,707 states.
- **The cycle check matters:** without it, IDS already needs 167k nodes at depth 12 instead of 5.6k (30× more).
- **IDS minimises moves, not cost:** its plans cost 0–27% more than A*'s (for example 52 vs 41 at depth 10).
- With a good heuristic, A* wins on both axes (10 KB at depth 18). IDS is the right tool only when memory is the binding limit
  and the heuristic is weak.
