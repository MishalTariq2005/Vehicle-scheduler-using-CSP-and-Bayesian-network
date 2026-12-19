Read these first: README.md, PROGRESS.md, docs/*.md, config.yaml, instance.json (it now has a `project_extension` block), oel_instance.py (the instructor's new generator, with `--project`), src/*.py, app.py, tests/test_core.py, and the project brief `CS-370_AI___Semester_Project_Smart_City_Delivery_Control_Tower.pdf` if it is in the folder. This repository already contains our finished OEL (Parts A–E: world model, search, rival, LLM dispatcher, Streamlit UI). Now extend it into the semester project "Smart City Delivery Control Tower" by doing the work below.

**Work in phases. Before writing any code, give me a short plan for every phase, including the design decisions marked DECIDE. Then wait for my OK. After each phase: run the tests, update PROGRESS.md, and tell me the new numbers.**

---

## Ground rules (apply to everything)

- **Never modify `oel_instance.py`.** Only import from it (`make_instance`, `make_project_extension`, `stamp`). Read all project settings from `instance.json["project_extension"]`; never hard-code them. `config.yaml` overrides must work for the project settings too, because the instructor may change a value at the viva and we must re-run within about 5 minutes.
- **Our project instance** (from `python oel_instance.py --project 470427 467741 486743`): fleet 5, vehicle capacity 4, capabilities V1 [standard, fragile], V2 [standard, fragile, hazmat], V3 [standard, fragile, hazmat], V4 [standard, hazmat], V5 [standard]. Special classes: fragile, hazmat. 47 parcels per day, 139 stress-test parcels, 8 slots, time windows 2 slots wide, 1 charging bay, extra risk causes public_event and vehicle_condition, risk λ = 1.01. Disruptions: slot 3 rush_parcel (4 new parcels), slot 5 road_closure (road segment 3), slot 6 rival_swarm (4 rival moves).
- **Write these yourself, from scratch:** search, Minimax, Alpha-Beta, backtracking, MRV, forward checking, min-conflicts and rejection sampling. Do not use python-constraint, OR-Tools, simpleai, AIMA code, networkx path functions or ready-made Minimax packages. **pgmpy** is allowed only for building the Bayesian network and for exact inference; add it to `requirements.txt` with a pinned version.
- **Seed all randomness from our CMS IDs** with `config.cms_seed(tag)`, using a new tag for each new purpose.
- **Every new table, figure, console output and UI screen must print the group stamp** (`params["stamp"]`).
- **Do not change any existing OEL result.** `python run_all.py` must still reproduce every existing `results/*.md` file with the same numbers, except for the files that Phase 1 and Phase 2 deliberately change. Put all new project outputs under `results/project/`.
- The third member's name in `config.yaml` is still `<Third Member Full Name>`. Remind me at the end so I can fill it in.
- Keep the code style of the repo: small functions, a "Why:" note in the docstrings for design choices, and simple English in the docs.

---

## Phase 0: Planner API (the brief asks for this explicitly)

Create `src/api.py` with:
- `plan(start, goals, *, costs=None, fuel=None, delivered=(), algorithm="astar")`, which returns the route (a list of cells) plus its cost. It wraps the existing `DeliveryProblem` and A* with our heuristic. It respects one-way streets, fuel and Heavy Cargo, and accepts an optional per-cell cost grid so Phase 4 can pass risk-aware costs. A `blocked` set handles the road closure.
- `cost(a, b, *, costs=None)`, which returns the cheapest one-way-aware travel cost between two cells. Cache it with the existing reverse-Dijkstra tables, and recompute when `costs` or `blocked` change.

All later phases call only these two functions to plan or measure travel. Add tests.

## Phase 1: Rival evaluation function, all 5 features in use (Task 1 fix)

The brief requires "at least four features". The current tuned weights set `chase` and `fuel` to 0 (and `escape` to 0 against the original chaser), so in effect only 2–3 features are used.
- Re-run the weight tuning against the **smart chaser** (our default for the project) with every weight strictly positive. For example: `chase ∈ {0.25, 0.5, 1}`, `fuel ∈ {0.25, 0.5, 1}`, `escape ∈ {0.5, 1, 2}`, `progress = 1`, `cargo = 2` (also try `cargo ∈ {1, 2}` if that stays fast). Use the same tuning seeds and protocol as before.
- Keep the old tuning table as `results/smart_chaser/c_weight_tuning_with_zero.md`, as evidence that zero weights were tested, and write the new one as `c_weight_tuning.md` / `c_tuned_weights.json`.
- Re-run the 30 evaluation games (Wilson 95% CIs) and the node counts per depth with the new weights. Report wins, draws and losses, captures per game, and how often replanning was needed. Show old → new.
- Update `docs/part_c.md` and `docs/viva_prep.md` with a short paragraph on why every feature now has a non-zero weight and what each one costs or gains.

## Phase 2: OEL gaps (small, but they cost marks)

- `results/b_scenarios.md` must report mean ± 95% CI for **path cost, nodes expanded, runtime and peak memory** for **all** algorithms, including BFS, DLS and IDS. IDS/DLS may hit the node budget; report "budget hit k/30" in that case. Add the runtime column, and keep the existing columns and numbers.
- Add one figure `results/b_routes_compare.png` that shows the routes of at least two algorithms on our instance (A* ours vs BFS, and Greedy), with the stamp.
- Add both to `run_all.py` and list the changed numbers.

## Phase 3: Task 2, fleet scheduling as a CSP

**Parcels.** Write a seeded generator, `src/fleet.py`, that makes the daily instance (47 parcels) and the stress-test instance (139). Each parcel has: a delivery cell (a free cell reachable both ways under one-way streets), a class (standard / fragile / hazmat, with proportions you choose and document), and a time window of width 2 slots inside 0..7.

**Variables and domains.** For each parcel, a (vehicle, slot) pair.

**Constraints.** Write them as a table in `docs/project_csp.md`:
- (a) the slot is inside the parcel's time window;
- (b) special parcels go only to vehicles with that capability;
- (c) a vehicle never carries more than 4 parcels per slot (one trip per slot);
- (d) travel time: the vehicle's route in a slot (depot → its parcels → depot, ordered by a cheap nearest-neighbour tour or exact for ≤ 4 stops) fits within the slot length L, computed with `api.cost`. DECIDE L from our map and document it;
- (e) depot limit: at most `charging_bays` (= 1) vehicles may use the depot in the same slot;
- (f) a rule from one of our twists, for example Heavy Cargo: the slot's route must be fuel-feasible from a full tank with burn = 1 + parcels on board, checked with our fuel logic.

**DECIDE how the depot limit works**, and explain it in the docs. If every trip needs the depot, only 8 trips fit in a day, which is fewer than 47 / 4. My suggestion: vehicles load between slots without blocking the depot; "using the depot" means a **recharging slot**, in which the vehicle does not deliver; and each vehicle needs at least one recharging slot per day (fuel twist). With 1 bay, the 5 vehicles need 5 different recharging slots, which leaves 5 × 7 × 4 = 140 parcel places for 47 parcels (and 139 in the stress test, which makes it tight). If you see a better interpretation, propose it in the plan.

**Solvers.**
- Backtracking with **MRV** (tie-break by degree) and **forward checking**, on the daily instance.
- **Min-conflicts** local search on the stress-test instance (max steps, random restarts, seeded; report how many conflicts remain if it does not reach 0).
- Also run plain backtracking (no MRV/FC) on the daily instance, with a time or assignment budget, as a baseline.

**Results** (`results/project/csp_*.md`): number of assignments tried, runtime, and solved yes/no, for each method on both instances. Add a short discussion of when each method works better. Also save the schedule (vehicle × slot table) as `results/project/schedule_day.md` and `.csv`.

## Phase 4: Task 3, delivery risk with a Bayesian network

**Network** (at least 6 nodes): Weather, RushHour, PublicEvent, VehicleCondition, Congestion, Delay. DECIDE the edges and explain them; for example Weather, RushHour and PublicEvent → Congestion, and Congestion, VehicleCondition and Weather → Delay. One query must show **explaining away**, so make sure the structure has a v-structure (for example Congestion → Delay ← VehicleCondition). Draw the graph to `results/project/bn_graph.png`.

**Data.** Write a "true world" simulator in `src/risk.py` with hidden CPTs that depend on our map: rush hour in certain slots, a public event near a seeded location, weather per day, and vehicle condition per vehicle. Run it **at least 2,000 times** and estimate every probability table by counting (with Laplace smoothing). Save the tables as `results/project/bn_cpts.md`.

**Inference.**
- At least 3 exact queries with pgmpy `VariableElimination`, for example P(Delay | rain, rush hour), P(Congestion | Delay) vs P(Congestion | Delay, bad vehicle) (explaining away), and P(Delay | public event).
- Write `rejection_sampling(query, evidence, n)` yourself. Compare its answers with the exact ones at n = 1,000 and 100,000 (absolute error, runtime, how many samples were accepted).

**Risk-aware planning.**
- Give each cell and slot a P(delay) from the network, using the local evidence (rush-hour zone, event zone, weather).
- Risk cost: `c' = c × (1 + λ × P(delay))` with λ = 1.01 from the instance.
- Pass it to `api.plan` and show **one route that changes** because of the risk (figure + cost before and after), in `results/project/risk_route_change.png`.

**Road segments.** Define 4 named road segments (for example north, east, south and west corridors, DECIDE), because the road_closure disruption targets "segment 3" and the dispatcher must answer questions such as "is the east corridor risky now".

## Phase 5: Task 4, integrated daily simulation and C0 / C1 / C2

**Daily loop** (`src/control_tower.py`), for each simulated day:
1. The CSP makes the schedule.
2. The planner routes each vehicle with risk-aware costs.
3. The vehicles move with slip 0.18 and replanning (reuse the simulator).
4. The rival runs: our chaser (smart), targeting the nearest vehicle. DECIDE how an interception counts in the fleet setting.
5. The actual delays are sampled from the true risk world.
6. When a disruption happens, the system **reschedules** the parcels that are not delivered yet, keeping past slots fixed:
   - slot 3, rush_parcel: 4 new parcels arrive;
   - slot 5, road_closure: segment 3's cells become blocked for the rest of the day;
   - slot 6, rival_swarm: DECIDE, for example the rival gets 4 extra moves, or 4 extra chasers for that slot.

Log every event in the same SENSE / REASON / ACT style.

**Configurations**, at least 10 seeded days each:
- C0 = OEL planner only (simple greedy assignment of parcels to vehicles, no CSP, plain costs);
- C1 = C0 + CSP scheduling;
- C2 = C1 + risk-aware costs.

Report mean ± 95% CI for the **on-time delivery rate, total route cost and number of rival interceptions** in `results/project/configs.md` plus a bar chart.

## Phase 6: Task 4, LLM dispatcher with four tools

- Extend `src/llm_agent.py` so that the LLM can call exactly these four tools: `plan_route`, `simulate` (now for the fleet day), `reschedule` (calls the CSP, for example "add a parcel", "vehicle 2 broke down", "close segment 1") and `query_risk` (calls the network for a segment, cell, slot or evidence). Fold the current fuel-feasibility check into `plan_route`'s result instead of keeping it as a separate tool.
- **Validate every argument before execution**: vehicle index, slot range, segment names, cells, classes and evidence values. Reject with a clear message and allow one retry, as now.
- Write **10 new plain-language requests** in `data/project_requests.json` (for example "deliver stop 3 first", "is the east corridor risky now", "vehicle 4 broke down, reschedule", "what's the delay risk in rain at rush hour"), each with the correct tool calls as the truth.
- Run them with qwen3:4b-instruct through Ollama and cache the replies as before. Report the success rate and **every case where the LLM chose the wrong tool or invented a value**, in `results/project/dispatcher_*.md`.

## Phase 7: Dashboard (Streamlit, `app.py`)

Add a **Control Tower** page (keep all existing pages working):
- the fleet on the map, with 5 vehicles in different colours and the routes for the selected day;
- the schedule table (vehicle × slot, parcel classes marked);
- a risk heat map overlay (P(delay) per cell for the chosen slot and evidence) and the segment names;
- the disruption timeline, with what was rescheduled;
- the rival;
- the dispatcher with the four new tools.

The **light/dark mode and the layout rules** (the page scrolls, and the grid never moves during playback) still apply. The stamp must show on every page.

## Phase 8: Reproducibility, tests and docs

- `python run_all.py` reproduces everything, the OEL results and `results/project/`. `python run_all.py --quick` covers the project too (fewer days or games).
- Add tests for: the CSP (every returned schedule satisfies all constraints (a)–(f), and MRV+FC solves the daily instance), min-conflicts (finds 0 conflicts on a small instance), the BN (the CPTs sum to 1, rejection sampling is close to exact at 100k), risk costs (always ≥ base costs), and the reschedule after each disruption (the schedule stays valid).
- Docs:
  - `README.md`: project commands, how to run the Control Tower page, and which project values can be changed in `config.yaml`.
  - New `docs/project_csp.md`, `docs/project_risk.md`, `docs/project_integration.md`, each with the formal model, design decisions and results.
  - `docs/project_report_notes.md`: every number the project report needs, grouped by Task 1–4, plus notes for a half-page **ethics** section. Cover who is affected if the risk model makes some neighbourhoods (the public-event or rush-hour zones) wait longer, what happens when the dispatcher gives a confident but wrong answer, and which safeguards we use (validation, honest rejection, fixed past slots, logging).
  - `docs/viva_prep.md`: likely questions on the CSP, MRV vs min-conflicts, explaining away, rejection sampling vs exact inference, why λ × P(delay), and C0/C1/C2.
- At the end, give me:
  1. the files you changed and created;
  2. every new or changed number (old → new);
  3. the exact commands to run everything and start the app;
  4. the DECIDE choices you made, in one line each, so I can put them in the report.
