# Project report notes: every number the report needs

Stamp: Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

All numbers come from the last full `python run_all.py` (43.7 min, 11/11 OEL + 8/8 project self-checks pass, log in
`results/run_all_log.txt`). Source files in brackets.

## Instance
- **City:** instance fb8c20d6, 20×20; depot (2, 18); fuel 140 with Heavy Cargo, 4 stations, 5 one-way corridors.
- **Project values:** fleet 5, capacity 4, V1 [std, fragile], V2/V3 [std, fragile, hazmat], V4 [std, hazmat], V5 [std].
  47 parcels/day, 139 in the stress test, 8 slots, windows 2 slots wide, 1 charging bay, λ = 1.01.
- **Disruptions:** slot 3 rush_parcel (4), slot 5 road_closure (segment 3 = west), slot 6 rival_swarm (4).
- **Planner API** (`src/api.py`): `plan(start, goals, …)` and `cost(a, b, …)`. A* through the API = 268 (the OEL optimum).

## Task 1: Rival (`results/smart_chaser/`, `docs/part_c.md` C.8)
- **Tuning:** 54 settings × 12 games against the relentless smart chaser, every weight > 0.
  - Best: chase 0.25, progress 1, cargo 1, fuel 1, escape 0.5 (tuning score 2.0).
  - The best zero-weight setting scored 1.5 (`c_weight_tuning_with_zero.md`).
- **30 evaluation games, new weights:** win 0/30 [0, 11], draw 3/30 = 10% [3, 26], loss 27/30 = 90% [74, 97];
  1.10 ± 0.40 captures per game.
- **Old weights, same games:** win 1/30, draw 3/30, loss 26/30; 0.70 ± 0.36 captures. Within each other's CIs
  (`c_old_vs_new.md`).
- **Replanning:** needed in 30/30 games; 20.5 ± 4.7 replans per game (13.5 after a slip + 7.0 to evade). Old weights: 19.4 ± 5.8.
- **Slip 0:** 30/30 wins with the new weights, against 22/30 with the old (`c_slip_replanning.md`).
- **Node counts at depth 6:** Minimax 454, Alpha-Beta 136 (70.0% saved), with our ordering 96 (78.9% saved); same value and
  move in 40/40 positions (`c_node_counts.md`).
- Most losses are strandings (22 of 27): slip + Heavy Cargo, not the rival.

## Task 2: Fleet CSP (`results/project/csp_*`, `docs/project_csp.md`)
- L = 306 (1.2 × the farthest depot round trip, 255). There are 140 parcel places (5 vehicles × 7 delivery slots × 4).
- **Daily (47):** MRV+FC 52 assignments, 0 backtracks, 0.45 s; plain backtracking 52, 0.11 s; min-conflicts 52, 0.34 s.
  All solved with 0 violations.
- **10 days:** MRV+FC 10/10 (0.63 ± 0.10 s); min-conflicts 10/10 (0.43 ± 0.05 s); plain backtracking 9/10 (one day hit the
  10⁶ budget).
- **Stress (139):** MRV+FC hit the 60 s budget (433,232 assignments); plain backtracking hit the 10⁶ budget (9.4 s);
  min-conflicts left **7 conflicts** after 100,720 assignments (58 s).
- The day-0 schedule is in `schedule_day.md`: every trip ≤ L (longest 289), 1–2 parcels per trip, one recharge slot per
  vehicle.

## Task 3: Risk (`results/project/bn_*`, `risk_route_*`, `docs/project_risk.md`)
- **Network:** 6 nodes; learned from 5,000 runs (Laplace +1). P(rain) 0.303 (true 0.300), P(RushHour) 0.203,
  P(PublicEvent) 0.027.
- **Queries:**
  - P(Delay) 0.282
  - P(Delay | rain, rush) **0.508**
  - P(Delay | event) 0.505
  - P(Delay | bad vehicle) 0.582
  - Explaining away: P(Congestion | Delay) **0.565** → P(Congestion | Delay, bad vehicle) **0.330**.
- **Rejection sampling:** |error| 0.004–0.029 at n = 1,000, and 0.001–0.013 at n = 100,000 (about 0.7–0.8 s).
  The public-event query accepts only 2.7% of samples, so it has the largest error.
- **Route change:** depot → (8,10), slot 0, clear, event on. Plain route 62 (risk-aware 81.1) → risk-aware route 64 (79.8).
  Routes change for 52–53 of 261 depot trips, almost always to an equal-cost route.
- **Segment risk** (rush slot 1, rain, event on): north 0.466, east 0.441, south 0.449, west 0.448.

## Task 4: Integration (`results/project/configs*`, `dispatcher_*`, `docs/project_integration.md`)
- **With disruptions, 10 days:**

| | On-time rate | Route cost | Interceptions |
|---|---|---|---|
| C0 | 0.769 ± 0.036 | 8318 ± 315 | 3.0 ± 1.0 |
| C1 | 0.769 ± 0.027 | 7429 ± 356 | 4.2 ± 2.6 |
| C2 | 0.796 ± 0.026 | 7192 ± 369 | 2.4 ± 1.4 |

- **Without disruptions:**

| | On-time rate | Route cost | Interceptions |
|---|---|---|---|
| C0 | 0.809 ± 0.048 | 9142 | 7.4 |
| C1 | 0.849 ± 0.047 | 8000 | 5.7 |
| C2 | 0.877 ± 0.044 | 7838 | 8.7 |

- **Dispatcher:** 8/10 = 80% [49, 94].
  - 0 requests with a wrong tool, 7 with an invented value, 2 with a wrong value. About 30 s per request.
  - Worst case: "vehicle 7" was rejected, then the retry invented vehicle 1, and that ran.

## Phase 2 (OEL gaps)
- `b_scenarios.md` now also has BFS (97,828 ± 18,240 nodes, cost 269.1, 29/30 plans worse than A*, budget hit 0/30), DLS and
  IDS (budget hit 30/30 at 300,000 nodes).
- All earlier rows are unchanged in nodes, cost, gap and # worse. Runtime and memory are re-measured.
- New figure `b_routes_compare.png`: A* 268 / 70 moves; BFS 306 / 68 moves; Greedy 453 / 106 moves.

## Ethics (half a page): notes

**Who is affected if the risk model makes some neighbourhoods wait longer.**
- Risk-aware costs make routes avoid the rush-hour roads and the public-event zone. Where the CSP has a choice, trips into
  those areas become relatively more expensive.
- Customers who live *inside* those zones (downtown around the event, people on main roads) can systematically get later
  or less reliable deliveries. Those areas are often the denser, poorer or busier parts of a city.
- The model also learns from data. If an area is rarely served, the network has few samples there (our rarest parent
  combination had only a handful of runs), and its estimates are the least reliable exactly where the harm would be.
- A fair system would watch the on-time rate *per segment*, not only the average, and cap how much later any one area may be
  served.

**A confident but wrong dispatcher.**
- Our measured example: "Vehicle 7 broke down." Validation rejected vehicle 7, but the LLM's retry invented vehicle 1. The
  system then rescheduled the whole day as if a working vehicle had broken down, and reported success.
- Other cases: invented slots and weather values that are valid, so validation cannot catch them (requests 2, 3, 9).
- The harm: real drivers and customers get a changed plan for no reason, and the user believes the system understood them.

**Safeguards we use.**
- **Validation before execution:** every argument is checked against the instance (vehicle range, slots, segment names, cells
  that exist and can be reached, classes, evidence values). Nothing runs on an invalid value.
- **Honest rejection:** a rejected call returns the exact reason; impossible requests are refused, not guessed. Parcels a
  closure makes unreachable are reported as *undeliverable today*, not silently dropped.
- **Fixed past slots:** rescheduling never rewrites what has already happened, and it changes as few future assignments as
  possible.
- **Logging:** every LLM reply, tool call, argument, rejection and result is logged (`dispatcher_traces.md`, the SENSE / REASON
  / ACT log), so a wrong action can be traced and undone.
- **What we would add:** no retry when the rejected value came from the user's own words; a human confirmation for actions
  that change the whole day (breakdown, closure); per-segment fairness monitoring.
