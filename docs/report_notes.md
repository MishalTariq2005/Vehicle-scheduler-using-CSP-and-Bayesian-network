# Report notes (for the 8–10 page IEEE report)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Every number here comes from the files in `results/`, which `python run_all.py` regenerates. Runtimes vary by about ±10%
between runs. Node counts, costs and game outcomes are deterministic (seeded from our CMS IDs).
Suggested report structure:
I. Introduction · II. Instance & twists · III. World model (A) · IV. Search (B) · V. Rival (C) · VI. LLM dispatcher (D) ·
VII. Experiments, ablation & failure analysis (E) · VIII. Ethics & reflection · IX. Conclusion.

## II. Instance and twists (`instance.json`, `docs/twists.md`, `results/grid.png`: the map in the UI's style, with the optimal route)

- `fb8c20d6`: 20×20 grid, 273 free cells, obstacle density 0.278. Costs: road 2, grass 4, mud 6, ford 9.
- Start (2,18). Stops S1 (17,18), S2 (4,4), S3 (6,2), S4 (3,7), S5 (13,13). Chaser with depth 6, slip 0.18.
- **Fuel:** 4 stations at (13,8), (11,12), (14,12), (9,12). The capacity drawn at random was 85 (infeasible). The minimum feasible
  capacity is 117, and we use **140** (= 1.2 × 117).
- **One-way:** 5 corridors, 17 road cells. All key cells remain mutually reachable.
- **Heavy Cargo (ours):** burn = 1 + parcels on board.
  - Minimum tank needed: 117 with it, **26 without it** (4.5× tighter).
  - Without stations it would be 247. Without one-way streets it stays 117.

## III. Part A (`results/costmap_benchmark.*`, `docs/part_a.md`)

- **Vectorised cost-map speed-up:** 7.7× on our 20×20 grid; 24× at 40×40; 57× at 100×100; 76× at 200×200; 20× at 500×500
  (memory-bound there).
- **Reflex agent ("go to the nearest stop"):** delivers S1 after 15 moves, then runs **out of fuel after 25 moves**,
  3 moves from a station.
- **PEAS / environment:** fully observable, stochastic + strategic, sequential, dynamic (static map), discrete, multi-agent.
  The agent is utility-based on top of a goal-based planner.

## IV. Part B (`results/b_*.md`, `docs/part_b.md`)

- **State:** (pos, delivered set, fuel), about 1.23 M states.
- **Optimal plan:** cost **268**, 70 moves. Order S5 → (station 14,12) → S1 → (station 11,12) → S3 → S2 → S4. Lowest fuel 15.
- **Instance table:**

  | Algorithm | Nodes expanded | Peak memory | Cost |
  |---|---|---|---|
  | A* ours | 1,691 | 559 KB | 268 |
  | A* ours without fuel check | 2,933 | 1.0 MB | 268 |
  | A* farthest | 37,074 | 10.9 MB | 268 |
  | A* Manhattan | 44,290 | 15.9 MB | 268 |
  | UCS | 57,121 | 16.4 MB | 268 |
  | BFS | 41,267 | 6.3 MB | 306 (+14.2%) |
  | Greedy | 1,963 | – | 453 (+69%) |
  | Weighted A* w=1.2 | 1,675 | – | 274 (+2.2%) |
  | Weighted A* Manhattan w=3 | 31,379 (−29%) | – | 274 (+2.2%) |
  | DLS / IDS | node budget (300k) hit | – | – |

- **30 scenarios** (mean ± 95% CI):
  - A* ours expands **2,625 ± 1,083** nodes against UCS 122,163 ± 18,985 (47× fewer).
  - Manhattan 94,580; farthest 74,642.
  - All find the same optimal cost, 251.1 ± 27.6.
- **h(start)/C\*:** ours 0.79 ± 0.04, farthest 0.17, Manhattan 0.06.
- **Consistency:** 0 violations over 185,484 edges. Admissibility on the optimal plan: 0 violations; mean h/h\* = 0.91.
- **Weighted A\* over 30 scenarios:** w=1.2 is worse in 8/30 (gap 0.31%); w=5 is worse in 28/30 (gap 6.97 ± 2.38%) with
  55% fewer nodes. Greedy is worse in 30/30 (+64.4%).
- **IDS vs A\*** (single-stop, depth 4–18):
  - IDS stores depth + 1 states.
  - With a 300-state memory limit, UCS fails from depth 10 and A*-Manhattan from depth 14, while IDS works up to depth 18
    (185k nodes).
  - The path cycle check cuts nodes 30× at depth 12.
- **Twist effect on the optimal plan:** all twists 268 · Heavy Cargo off **228** (order changes to S1 first) · one-way off 267 ·
  fuel off 228.

## V. Part C (`results/c_*.md`, `docs/part_c.md`)

- **Game rules:**
  - chaser drives only on road and grass, sight 7, depth 6
  - game mode when the chaser is ≤ 5 moves away; 11×11 window; 6 plies
  - capture = +30 cost and the chaser returns to its lair; 3rd capture = loss
- **Rival = smart chaser** (same chaser type + near-route lair, patrol, 8-turn memory, cut-off on our predicted A* path,
  anti-loop). A plain random-lair chaser sat on one of 41 small road/grass islands and rarely moved. All tables are in
  `results/smart_chaser/` unless noted.
- **Node counts (Minimax / Alpha-Beta unordered / Alpha-Beta ordered):**

  | Depth | Minimax | AB unordered | AB ordered |
  |---|---|---|---|
  | 2 | 11 | 9 | 9 |
  | 3 | 30 | 22 | 19 |
  | 4 | 69 | 40 | 33 |
  | 5 | 190 | 78 | 60 |
  | 6 | 454 | 136 (−70.0%) | 96 (**−78.9%**) |

  Same value and move in 40/40 positions. Time per decision at depth 6: 3.1 ms vs 0.9 ms (about 3.5×).
- **Tuning (54 settings × 12 games, relentless smart chaser, every weight > 0):** best chase 0.25, progress 1, cargo 1, fuel 1,
  escape 0.5 (score 2.0; the best zero-weight setting scored 1.5).
- **30 games** (Wilson 95% CI):

  | Agent | Win | Draw | Loss | Captures/game | "Caught 3 times" losses |
  |---|---|---|---|---|---|
  | Tuned Alpha-Beta | 0% [0, 11] | 10% [3, 26] | 90% [74, 97] | 1.10 | 5 |
  | Hand-picked weights | 0% | 3% | 97% | 1.57 | 9 |
  | No fuel reserve | 7% | 7% | 87% | 1.00 | 5 |
  | Plan-only | 0% | 0% | 100% | 1.77 | 14 |

  Losses: 22 of 27 are strandings.
- **Slip sweep** (win rate): p = 0 → 100%; 0.18 → 0% (10% draws); 0.3 → 0%; 0.5 → 0% (28/30 stranded).
  - At 0.18: 13.5 slips and slip replans per game, plus 7.0 evasion replans.
  - **32/33 captures happened within 2 turns of a slip.**
- **Deterministic optimal plans keep no fuel slack.** Lowest fuel on the plan at capacity 140/159/170/180: 15/9/7/17.
- **No rival vs smart chaser** (`results/c_rival_upgrade.md`, 30 games, slip 0.18):

  | Rival | Agent | Win | Draw | Loss | Captures/game | Caught ×3 | Stranded | Turn limit | Back-and-forth max | Never moved |
  |---|---|---|---|---|---|---|---|---|---|---|
  | No rival | either | 33% [19, 51] | 0% | 67% | 0.00 | 0 | 20 | 0 | 7 | – |
  | Smart | Alpha-Beta | 0% [0, 11] | **10%** | 90% | **1.10** | **5** | 22 | 0 | 3 | 0/30 |
  | Smart | plan-only | 0% [0, 11] | 0% | 100% | **1.77** | **14** | 16 | 0 | 0 | 0/30 |

  Against the smart chaser game search clearly matters: fewer captures, and 5 instead of 14 "caught 3 times" losses.
  Its cost shows up as fuel: strandings rise from 20 to 22.
- **Robot without a rival** (`results/c_no_rival.md`, 30 games per cell; win rate):

  | Slip | Cap 140 | Cap 170 | Cap 200 |
  |---|---|---|---|
  | 0.00 | 100% | 100% | 100% |
  | 0.18 | 33% | 60% | 63% |
  | 0.30 | 7% | 20% | 7% |

  Every loss is a stranding. Slip + Heavy Cargo, not the search, cause the failures.

## VI. Part D (`results/d_*.md`, `docs/part_d.md`)

- **Model:** qwen3:4b-instruct (we switched from the thinking qwen3:4b, which took 6–14 min per reply on CPU), temperature 0.
  Average reply 25 s.
- **Success:**

  | Agent | Success | Tool calls/request | LLM calls/request |
  |---|---|---|---|
  | Direct planner | **20/20** | 1.10 | 0 |
  | LLM | **10/20 (50%)** [30, 70] | 1.20 | 1.00 |
  | LLM + validation | **11/20 (55%)** [34, 74] | 1.50 | 1.30 |

- **Errors** (requests affected, no-validation mode):
  - **invented arguments: 15.** These include stop numbers instead of cells, and constraints nobody asked for: max_cost 100;
    a copied order 1→5; avoid mud.
  - **ignored constraint: 4**
  - **wrong tool: 1**
- **Validation:** fixed request 15 (a made-up stop). Requests 4, 9 and 18 were right only by luck without it. Bad arguments
  executed silently: 6 without validation, 0 with it. Validation cannot catch well-formed hallucinated constraints.

## VII. Part E: ablation and failure analysis (`results/e_ablation.*`)

**Ablation** (A* nodes over 30 scenarios, mean ± CI; every variant finds the optimal cost):

| Variant | Nodes | Relative | h(start)/C\* |
|---|---|---|---|
| Full heuristic | 2,625 ± 1,083 | 1.00× | 0.79 |
| − fuel check (Heavy-Cargo awareness) | 4,222 ± 1,805 | **1.61×** | 0.79 |
| − MST (nearest stop only) | 43,999 ± 7,999 | **16.8×** | 0.13 |
| − true one-way-aware costs (Manhattan) | 94,580 ± 15,897 | **36×** | 0.06 |

The fuel check does not change h at the start state (0.79 both ways). It helps by pruning fuel-dead branches during the search.

**Failure analysis:**

1. **Planning.**
   - BFS optimises moves, not cost (+14%).
   - Greedy ignores g (+64%).
   - IDS cannot reach depth 70 within any reasonable node budget.
   - Weighted A* gains little when h is already tight.
2. **Uncertainty (the dominant failure).**
   - Heavy Cargo makes early slips expensive (up to 12 fuel each).
   - Cost-optimal plans run the tank down, so slips strand the agent.
   - A preferred fuel reserve helps (+7 percentage points of wins), but the first leg (16 moves at 6 fuel each from 140) can't
     hold a reserve.
3. **Adversary.**
   - Captures come almost entirely right after slips.
   - A random-lair chaser often could not reach us at all (island problem). The smart chaser fixes that, and depth-limited
     search then livelocks unless anti-loop is on (repetition penalty + 3-fold detour).
   - Minimax's deterministic model is the weak point; Expectiminimax would model the 0.82 / 0.09 / 0.09 outcomes.
4. **LLM.**
   - It fills optional arguments, copies context into arguments, and confuses stop numbers with coordinates.
   - It reasons correctly but then acts wrongly (trace A).
5. **Bugs found during development (worth one paragraph):**
   - The fuel dead-end check misjudged goal states inside one-way dead ends.
   - Replanning thrash with a hard reserve: games cost about 600 instead of about 270.
   - An unbeatable first chaser design.

**UI (Part E):** the official UI is Streamlit (`streamlit run app.py`).
- Views: simulation playback, route planning, rival node counts, LLM dispatcher.
- Also: a map editor with validation, light/dark mode, and a fixed-height grid and log.

## VIII. Ethics and reflection (draft, about half a page)

**Who is affected by a wrong decision?**
- **Customers:** a stranded robot or a capture means late or missed parcels. At slip 0.18 our agent fails to deliver everything in
  about 70% of runs, so a real deployment would need a human fallback.
- **Other road users and pedestrians:** a planner that ignored one-way streets, or a robot that slips sideways, creates unsafe
  situations. This is why one-way legality sits *inside* the transition model and cannot be switched off by the dispatcher.
- **The operator:** an LLM dispatcher that silently drops part of a request (request 15: a non-existent stop turned into a normal
  plan) causes misplaced trust. The operator thinks the order was honoured when it wasn't.
- **The company / robot owner:** fuel strandings cost recovery trips; extra caution costs money (Part C: +58 cost per game for
  unnecessary evasion).

**Safeguards in our design:**
1. The LLM never moves the robot or produces a route. It only proposes tool arguments. Our own verified planner (admissible,
   consistent A*) does the planning, and a fuel-feasibility check runs before any plan.
2. A validation layer checks every LLM argument against the instance (real stops, valid cells, terrain names, fuel range, one-way
   legality of routes) and **rejects instead of guessing**. Silent execution of bad arguments went from 6 requests to 0.
3. Infeasible requests are reported honestly ("cheapest route costs 268 > 250") instead of returning a plan that breaks the
   constraint.
4. A preferred fuel reserve against slips, and replanning after every slip.
5. Full logging and reproducibility: every LLM reply is cached, every error is logged, and every result is seeded from our CMS IDs.
   Decisions can be audited.
6. A local model: no customer or route data leaves the machine.

**Limitations and reflection:**
- Validation cannot detect well-formed but unrequested constraints (`max_cost: 100`). A real system should read the parsed
  constraints back to the human for confirmation.
- Our game assumes deterministic moves while the world slips. The results show this is exactly where captures happen.
- The rival's rules were designed by us (terrain-restricted, limited sight), which shapes the win rates, so they should not be
  read as general claims.
- On reflection, the biggest lesson is that **an optimal plan in a deterministic model can be the most fragile plan in the real,
  stochastic world**.
