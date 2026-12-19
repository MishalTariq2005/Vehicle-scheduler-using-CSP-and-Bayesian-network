# Project Task 4: Integrated control tower and LLM dispatcher

Stamp: Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Code:
- `src/control_tower.py`: the daily loop.
- `src/project_integration.py`: C0 / C1 / C2.
- `src/llm_agent.py` (`FleetDispatcher`, `fleet_tool_specs`, `run_fleet_request`) and `src/project_dispatcher.py`: the
  dispatcher.
- Dashboard: `streamlit run app.py` → **Control Tower**.

## 1. The daily loop (one simulated day)

1. **Schedule:** the CSP (MRV + FC; min-conflicts as a fallback) in C1/C2, a greedy assignment in C0.
2. **Route:** each (vehicle, slot) trip is planned with `api.plan(depot, parcel cells, end=depot)`, which is the OEL A* with
   our heuristic plus the cheapest return leg. C2 uses the risk-aware costs of that slot.
3. **Move:** all trips of a slot move turn by turn, one cell per turn.
   - Slip 0.18 (the OEL `slip_outcome`); the trip replans after every slip.
   - Fuel follows the Heavy Cargo rule; stations refuel.
   - A loaded vehicle within 5 moves of the rival chooses its move with our tuned **Alpha-Beta** (the OEL `best_move`). Its
     evaluation sees that trip's own parcels through a per-trip game context.
4. **Rival:** our smart chaser hunts the **nearest loaded vehicle**.
   - Within the trigger distance: its own Alpha-Beta.
   - In sight: it cuts off the target's planned route.
   - Otherwise: memory, then patrol.
5. **Delays:** after each trip, its delay is sampled from the **hidden true world**, using the cells it really drove. A delayed
   trip takes 1.5× its time.
6. **Disruptions:** past slots stay fixed; the parcels not delivered yet are rescheduled, and every variable first tries its
   old value, so the plan changes as little as possible.
   - Slot 3 **rush_parcel:** 4 new parcels (windows from slot 3).
   - Slot 5 **road_closure:** segment 3 (west): its road cells are blocked for the rest of the day; parcels that can no longer
     be reached are reported as *undeliverable today* (not silently dropped).
   - Slot 6 **rival_swarm (DECIDE):** the rival gets **4 extra moves**, used as one sprint towards the cut-off point the first
     time a vehicle is in sight. Why: the generator's comment defines the target as "#rival moves".
   - Parcels missed in a slot (stranded or intercepted trip) are rescheduled from the next slot. If a window has passed they
     may still go, but late.

Every step is logged as SENSE / REASON / ACT / RIVAL (`results/project/day_log.md`, and per slot in the dashboard).

**DECIDE: what an interception means in a fleet.**
- The rival catching a vehicle that still carries parcels = 1 interception.
- That vehicle loses 30 time units (the OEL capture penalty), so its remaining parcels may become late.
- The rival is sent back to its lair.
- Empty vehicles are not targets: the rival hunts parcels.

**On time** = delivered in a slot inside the parcel's window, with the arrival time (× 1.5 if the trip was delayed) ≤ L.

## 2. Configurations (DECIDE C0)

- **C0** = OEL planner only. Each parcel goes to the capable vehicle with the fewest parcels in the earliest slot of its window,
  with only capacity and capability respected (no trip-length, depot or fuel rule) and plain costs.
- **C1** = C0 + the CSP schedule (constraints (a)–(f)).
- **C2** = C1 + risk-aware costs c(1 + λP) from the learned network, using that day's weather and event as evidence.

The same seeded days are used for all three (seeds `ct-day-k`, `ct-world-k`, parcels `parcels-day-(100+k)`).

## 3. Results: 10 days each (`configs.md`, `configs.png`; mean ± 95% CI)

**With the instance's disruptions:**

| | On-time rate | Route cost | Interceptions | Stranded trips | Delayed trips | Undeliverable |
|---|---|---|---|---|---|---|
| C0 | 0.769 ± 0.036 | 8318 ± 315 | 3.0 ± 1.0 | 4.6 ± 1.4 | 13.2 ± 2.8 | 8.0 ± 1.2 |
| C1 | 0.769 ± 0.027 | 7429 ± 356 | 4.2 ± 2.6 | 3.8 ± 1.7 | 10.8 ± 2.1 | 6.8 ± 1.3 |
| C2 | **0.796 ± 0.026** | **7192 ± 369** | **2.4 ± 1.4** | 3.6 ± 1.0 | 10.8 ± 2.3 | 6.6 ± 1.1 |

**The same days without disruptions** (`configs_no_disruption.md`):

| | On-time rate | Route cost | Interceptions |
|---|---|---|---|
| C0 | 0.809 ± 0.048 | 9142 ± 466 | 7.4 ± 3.8 |
| C1 | 0.849 ± 0.047 | 8000 ± 417 | 5.7 ± 2.2 |
| C2 | **0.877 ± 0.044** | **7838 ± 494** | 8.7 ± 5.0 |

**What the numbers say.**
- **The CSP saves route cost clearly:** −11% with disruptions and −12% without (C0 → C1; the CIs do not overlap). C0 ignores trip
  length, so its trips mix far-apart parcels; the CSP's trip rule (d) only allows groups whose depot round trip fits in L.
- **On-time rate rises C0 → C1 → C2** without disruptions (0.81 → 0.85 → 0.88). With disruptions C2 is best (0.80). The CIs
  overlap, so with 10 days this is a trend, not a proven difference. The main cause of lateness is shared by all three:
  slip + Heavy Cargo strandings and the road closure, which makes 7–8 parcels a day unreachable after slot 5.
- **Risk-aware costs (C1 → C2):** a little cheaper (7429 → 7192) and slightly more on time. As Task 3 showed, with λ ≈ 1 the
  risk costs mostly pick the safer of two equal-length routes, so the effect is small.
- **Interceptions** vary a lot from day to day (wide CIs) and show no clear order. The rival's success depends far more on where
  its lair is than on the schedule.
- **Rescheduling is stable:** on day 0 the slot-5 closure and the slot-6 swarm moved no already-planned parcel, and the
  rush-parcel reschedule moved 2 (`disruption_timeline.md`). That is the "previous value first" rule.

## 4. The LLM dispatcher (4 tools)

| Tool | What it does | Validation (before anything runs) |
|---|---|---|
| `plan_route` | Route for the stops (a stop order, avoided terrain, an algorithm; optionally risk-aware for a slot and weather). **Includes the fuel-feasibility result** (feasible, final fuel, minimum fuel, station visits), which was a separate tool in the OEL. | stops must be real stops, no duplicates; terrain, algorithm, slot 0..7, weather clear/rain; risk_aware needs a slot |
| `simulate` | One fleet day (C0/C1/C2, with or without disruptions) | day 0..99, config C0/C1/C2 |
| `reschedule` | `add_parcel` / `vehicle_breakdown` / `close_segment`, from a slot, starting from the day-0 MRV+FC schedule | action; vehicle 1..5; segment name; cell inside the grid, free, reachable both ways; class; window inside 0..7 |
| `query_risk` | P(delay) for a segment or cell at a slot, or for given evidence | segment name, cell, slot, weather, true/false flags, good/bad; a place OR evidence, not both |

- A rejected call goes back to the LLM with the reasons, and it gets **one retry**, as in the OEL.
- Empty values ("" or []) count as "not given", and names are lower-cased. Nothing else is fixed for the model.

**Results** (qwen3:4b-instruct, temperature 0, cached in `data/project_llm_cache.json`): **8/10 = 80% [49, 94]**, about 30 s
per request on our CPU.

Every failure and invented value (`dispatcher_errors.md`):

| # | Request | What went wrong |
|---|---|---|
| 1 | "Deliver stop 3 first." | **Wrong value:** the LLM sent no stop order and invented `algorithm: greedy`, slot 0 and weather clear. (The correct call returns "infeasible": under Heavy Cargo, stop 3 first cannot be done from a full tank, which is a real finding.) |
| 2 | "Is the east corridor risky now?" | Success, after a retry. The first call added `rush_hour: true` to a segment query and was rejected; the retry still invented slot 3 and weather clear. |
| 3 | "Vehicle 4 broke down" | Success, but it invented "from slot 1". |
| 4 | "Delay risk in rain at rush hour?" | Success after a retry. The first call invented cell [0, 0] (an obstacle) and vehicle_condition "standard". |
| 8 | "Risk-aware route for slot 1 in the rain" | Success after a retry. It first put "risk_aware" in the algorithm field. |
| 9 | "Bad vehicle during a public event?" | Success, but it added slot 0 and rush_hour false, which changes the evidence a little. |
| 10 | "Vehicle 7 broke down" (we have 5) | **The worst case.** Validation rejected vehicle 7 correctly, but on its retry the LLM **invented vehicle 1**, and that reschedule ran. A confident, well-formed, wrong action. |

**Lessons.**
- Validation stops every invalid value (7 requests had at least one). The small model fills optional arguments with made-up
  values, and they are hard to catch when they are *valid*, like the extra slot 1 in request 3.
- The retry is a double-edged safeguard. It fixed requests 2, 4 and 8, but in request 10 it turned an honest "no such vehicle"
  into a wrong action. A stricter rule would be: when the rejected value is one the user typed (here "7"), answer the user and
  do not retry.

## 5. Dashboard (Control Tower page)

- Day / configuration / disruptions / slot controls.
- The map: the 5 vehicles in their own colours with their trails, and a smooth in-browser animation (Play + turn slider) of
  the vehicles and the rival.
- The P(delay) heat map with the segment names, closed roads (✕), and parcels by class (green ring = on time).
- Stat cards, segment risk, the disruption timeline, the slot's SENSE / REASON / ACT / RIVAL log, the vehicle × slot schedule
  (any version), and the 4-tool dispatcher.
- Layout rules: the grid has a fixed height and never moves during playback, the page scrolls, light/dark come from the same
  CSS variables, and the stamp is shown at the bottom.
