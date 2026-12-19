# Project Task 3: Delivery risk with a Bayesian network

Stamp: Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Code: `src/risk.py` (model, learning, inference, sampling, risk map, segments), `src/project_risk.py` (experiments).
Run: `python src/project_risk.py` → `results/project/bn_*`, `risk_route_*`.

## 1. The network (6 binary nodes)

| Node | States | Parents |
|---|---|---|
| Weather | clear / rain | – |
| RushHour | no / yes | – |
| PublicEvent (our extra cause 1) | no / yes | – |
| VehicleCondition (our extra cause 2) | good / bad | – |
| Congestion | low / high | Weather, RushHour, PublicEvent |
| Delay | no / yes | Congestion, VehicleCondition, Weather |

Figure: `results/project/bn_graph.png`.

**Why these edges (DECIDE).**
- Weather, rush hour and a public event all fill the roads, so they cause **Congestion**.
- A delay comes from congestion, from a vehicle in bad condition (breakdowns, slow loading), and directly from rain (slower
  driving even on an empty road). So **Delay** has three parents.
- Vehicle condition has nothing to do with traffic, so it is not a parent of Congestion.
- **Congestion → Delay ← VehicleCondition is a v-structure.** Congestion and VehicleCondition are independent until we observe
  Delay; once we see a delay, learning that the vehicle was bad makes congestion less likely. That is explaining away.

## 2. The data: a hidden "true world" (`TrueWorld`)

The planner never sees these numbers. They only generate data.
- **Weather** is drawn per day: rain with probability 0.3.
- **Rush hour** = a rush slot (`project.rush_slots` = 1, 2, 5, 6) **and** a road cell. Main roads jam; grass and mud lanes do not.
- **Public event:** on 40% of days, centred on a seeded downtown cell (7, 10), radius 3. **DECIDE:** the centre must be within
  n/4 of the grid centre and 2 × radius away from the depot. Our first seeded centre fell on the depot (every trip affected),
  the second in a corner (no trip affected); neither tests anything.
- **Vehicle condition:** each vehicle has its own hidden chance of a bad day (seeded, 5–35%).
- **Congestion and Delay** use noisy-OR tables.
  - Congestion: leak 0.08, rain 0.25, rush 0.45, event 0.70.
  - Delay: leak 0.04, congestion 0.55, bad vehicle 0.45, rain 0.15.
  - Why noisy-OR: each cause can produce the effect on its own.

**Learning.** 5,000 runs (the brief asks for at least 2,000); each run is a random day, slot, vehicle and delivery cell. Every
table is estimated by counting with Laplace smoothing (+1), in `results/project/bn_cpts.md`, next to the hidden value as a
check.
- Common parent combinations are learned within about 0.01–0.04: P(rain) = 0.303 (true 0.300);
  P(Congestion | clear, no rush, no event) = 0.086 (true 0.080).
- Rare combinations are not: rain + rush + event appears in only a handful of runs, so its row is noisy. This is the price of
  learning by counting, and smoothing keeps such rows away from 0 and 1.
- P(RushHour) = 0.203 and P(PublicEvent) = 0.027 come from OUR map (its road share and the event zone), not from a number we
  chose.

## 3. Exact inference (pgmpy VariableElimination), `bn_queries.md`

| Query | P |
|---|---|
| P(Delay = yes) (prior) | 0.282 |
| P(Delay \| rain, rush hour) | **0.508** |
| P(Delay \| public event) | 0.505 |
| P(Delay \| bad vehicle) | 0.582 |
| P(Congestion = high \| Delay) | **0.565** |
| P(Congestion = high \| Delay, bad vehicle) | **0.330** (explaining away) |

**Explaining away in one sentence:** a delay makes congestion likely (0.565), but once we also know the vehicle was in bad
condition, the bad vehicle already explains the delay, so congestion drops to 0.330, below half.

## 4. Rejection sampling (ours) vs exact, `bn_sampling.md`

`rejection_sampling(cpts, query, evidence, n)` draws n prior samples in topological order and keeps only those that agree with
the evidence.

| Query | \|error\| at n = 1,000 | accepted | \|error\| at n = 100,000 | accepted | time at 100k |
|---|---|---|---|---|---|
| P(Delay \| rain, rush) | 0.028 | 69 (6.9%) | 0.002 | 6,064 | ~0.8 s |
| P(Delay \| public event) | 0.029 | 30 (3.0%) | 0.013 | 2,715 | ~0.8 s |
| P(Congestion \| Delay, bad vehicle) | 0.009 | 106 | 0.001 | 11,970 | ~0.7 s |
| P(Delay) | 0.009 | 1,000 | 0.002 | 100,000 | ~0.8 s |

- The error shrinks roughly as 1/√(accepted samples), not 1/√n. Rare evidence (a public event: 2.7%) wastes 97% of the samples,
  so even at 100,000 samples its error (0.013) is about 10 times the others.
- Exact inference answers each query in milliseconds and has no error. On a 6-node network VE is the right tool; sampling only
  pays off for networks too large to sum out.

## 5. Risk-aware planning

- Each cell and slot gets P(delay) from the **learned** network.
  - The evidence is RushHour (rush slot and a road cell), PublicEvent (event on and inside the zone), and Weather if known.
  - VehicleCondition is summed out, because a road's risk is the same for every vehicle.
- Risk cost: **c' = c × (1 + λ × P(delay))**, with λ = 1.01 from the instance.
  - Why multiply: risk scales with how long you spend in the cell. A cell with P = 0 keeps its cost, and P = 1 doubles it
    (λ ≈ 1).
  - c' ≥ c always, so our heuristic, computed on the c' grid, stays admissible.
- The costs go into `api.plan(..., costs=c')`. A test checks c ≤ c' ≤ c(1 + λ) on every cell.

**Route that changes** (`risk_route_change.png`, `.md`): depot (2,18) → (8,10), slot 0, clear, event on.
- With plain costs: 14 moves, cost 62 (risk-aware 81.1).
- With risk-aware costs: 16 moves, cost 64 (risk-aware 79.8). It goes around the event zone.

**How often routes change** (`risk_route_counts.md`): 52–53 of 261 depot trips change their route in every situation, but
almost always to another route of the **same** plain cost (only 1 real detour).
- Why: in a rush slot every road cell gets nearly the same P(delay), so the multiplier is almost uniform. With λ ≈ 1 the extra
  cost of an event-zone cell (about +0.6 per cell) is smaller than a 2-move detour (≥ 4).
- Risk-aware costs therefore mainly break ties towards safer equal-length routes. A larger λ would buy more detours, at a
  higher plain cost.

## 6. Road segments (DECIDE)

- The 4 triangles cut by the grid's diagonals: **0 north, 1 east, 2 south, 3 west**. Each corridor = the road cells of its
  triangle (26 / 24 / 30 / 28).
- Why: every cell belongs to exactly one segment, they are equal in size, and the definition works for any grid size.
- The `road_closure` disruption (segment 3 = **west**) blocks the west road cells, except the depot and the charging stations.
- Segment risk = mean P(delay) over the segment's free cells (`bn_segments.md`). For example, in rush slot 1 with rain and the
  event on: north 0.466 (it holds the event), east 0.441, south 0.449, west 0.448. This is what `query_risk(segment=...)`
  returns.
