# Viva preparation: likely questions, short answers (from OUR results)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Each member should be able to answer every question. Numbers are from `results/` (see `docs/report_notes.md`).

## Instance and twists

**Q1. What is your instance?**
`fb8c20d6`:
- 20×20 grid; costs road 2, grass 4, mud 6, ford 9
- start (2,18); stops (17,18) (4,4) (6,2) (3,7) (13,13)
- chaser with depth 6; slip 0.18
- twists: fuel + one-way streets, plus our Heavy Cargo

The instructor can regenerate it with `python oel_instance.py 470427 467741 486743`.

**Q2. How did you choose the twist parameters?**
Deterministically, from a random generator seeded with sha256(sorted CMS IDs + "twists"):
- **4 stations** on random free cells.
- **Capacity:** drawn at 85, which was infeasible. The minimum feasible is 117, found with a search. We use 1.2 × 117 = **140**
  to leave a margin for slips.
- **One-way streets:** 5 straight road corridors, kept only if every key cell can still reach every other in both directions.

**Q3. Explain Heavy Cargo and why it matters.**
- Fuel per move = 1 + parcels on board, so 6 at the start and 1 at the end. The path cost is unchanged.
- It needs no new state variable, because parcels = 5 − |delivered|.
- It makes delivery **order** matter for fuel. With it, the optimal plan delivers S5 first and refuels next to it. Without it,
  S1 goes first and the cost drops from 268 to 228.
- The minimum tank goes from 26 to 117.

**Q4. Why must fuel be in the search state?**
Same cell, same deliveries, but 10 fuel instead of 100 is a different situation: one can reach the next stop, the other can't.
If fuel were left out, the search would merge them and could return a plan that runs dry.

## Part A

**Q5. Why is the vectorised cost map faster?**
`table[grid]` does the lookup for all cells in one compiled loop instead of 400 interpreted if/else steps. The speed-up is 7.7×
on our grid and 76× at 200×200 (mid-size values vary between runs). It drops at 500×500 because the temporary arrays no longer fit in the CPU cache.

**Q6. Classify the environment.**
- Fully observable (no fog).
- Stochastic (slip) and strategic (chaser).
- Sequential: fuel and cargo make early choices matter later.
- Dynamic (the chaser moves), although the map itself is static.
- Discrete.
- Multi-agent, competitive.

**Q7. Why does a simple reflex agent fail?**
We ran one ("step toward the nearest stop"). It ran out of fuel after 25 moves, 3 moves from a station. It has no lookahead,
so it never decides to refuel, and it has no memory of which stops are done.

## Part B

**Q8. Why is your heuristic admissible?**
Any remaining route must:
1. reach some undelivered stop first, which costs ≥ the cheapest true cost to the nearest stop; then
2. connect all the remaining stops. The legs between them form a path, a path is a spanning tree, so they cost ≥ the MST.

Station detours only add cost, and the fuel limit only removes plans. The fuel check returns ∞ only for states that can
provably reach neither a station nor a stop, so they really are dead. Empirically: 0 violations on the optimal path, and
h/h* = 0.91 on average.

**Q9. Is it consistent?**
- The nearest-stop term is a true shortest-path distance, so it obeys the triangle inequality.
- When a stop is delivered, the MST shrinks by at most the edge that connected it.
- The dead-end check never goes from ∞ back to finite.

Empirically: 0 violations over 185,484 edges.

**Q10. What makes it different from the textbook?**
- It uses true costs that respect one-way streets (reverse Dijkstra from each stop), not Manhattan distance.
- It adds an MST over *all* remaining stops.
- It adds a Heavy-Cargo-aware fuel dead-end test.

Ablation: removing the MST costs 16.8× more nodes, removing true costs 36×, removing the fuel check 1.6×.

**Q11. Why does BFS give a worse plan?**
BFS minimises the number of moves (68), not the cost. The cheapest plan has 70 moves (268), while BFS's plan costs 306.

**Q12. Show an inadmissible but faster variant.**
Weighted A*, `f = g + w·h`:
- Over 30 scenarios, w=5 expands 55% fewer nodes but gives a worse plan in 28/30 (+7.0%).
- On our instance, w=1.2 gives 274 instead of 268.
- Greedy is the extreme case: +64%.

**Q13. IDS under a memory limit?**
- IDS stores only its current path (depth + 1 states). With a cap of 300 stored states, UCS fails from depth 10 and A*-Manhattan
  from depth 14, while IDS still solves depth 18.
- The cost is time: IDS re-expands shallow levels, needing 185k nodes at depth 18, and it cannot solve the full 70-move problem.

**Q14. How do you avoid revisiting states on the current path?**
We skip a child if the current path already has the same (position, delivered) with **at least as much fuel**. Coming back with
less or equal fuel is useless, while coming back with *more* fuel (after a station) can help, so that is allowed. This cut nodes
30× at depth 12.

## Part C

**Q15. Why a reduced game, and how did you reduce it?**
The full game has about 336 M states. So we search only when the chaser is ≤ 5 moves away, only inside an 11×11 window around us,
and only 6 plies deep, with an evaluation function at the leaves.

**Q16. Why does pruning save fewer nodes with your move ordering than you might expect?**
Our ordering saves 78.9% at depth 6, against 70.0% without ordering, so it adds about 9 points. Reasons:
- Each position has only 2–4 legal moves (walls and one-way streets), so even unordered Alpha-Beta often tries a good move first.
- At shallow depth there is almost nothing to prune (17% at depth 2).
- "Flee first" is not always the best move. When the chaser is at the window edge, heading for the stop is better, so sometimes
  the wrong move is tried first.

**Q17. Explain your evaluation function and the tuning result.**
Five features:
- chaser distance (true path, terrain-aware)
- −remaining cost (our Part B heuristic)
- −parcels on board (rewards deliveries; Heavy Cargo)
- fuel slack before we must refuel
- escape moves

The brief needs at least four features **in use**, so we tuned against the smart chaser with every weight > 0
(54 settings × 12 games, docs/part_c.md C.4 and C.8). The best setting is chase 0.25, progress 1, cargo 1, fuel 1, escape 0.5 (tuning
score 2.0 vs 1.5 for the best zero-weight setting). On 30 evaluation games old and new are within the CIs (wins 1 vs 0, draws 3
vs 3, captures 0.70 vs 1.10), but at slip 0 the new weights win **30/30** (old 22/30), mainly through the fuel-slack feature.
What each feature buys: chase = distance before the terminal values see a capture; fuel = no evasive move that strands us
(Heavy Cargo burns up to 6 per move); escape = stay out of dead ends; progress + cargo = keep delivering.

**Q18. What happens when caught?**
+30 cost, and the chaser is sent back to its lair. The 3rd capture is a loss.

**Q19. What breaks if slip = 0.5?**
Everything: **0% wins, 28/30 stranded.** Half of all moves fail, and each failed move costs up to 12 fuel under full cargo, so the
first leg can't be completed on 140 fuel. Win rate by slip: 0 → 100%, 0.18 → 0% (10% draws), 0.3 → 0%, 0.5 → 0%.

**Q20. What does the deterministic assumption get wrong?**
- The cost-optimal plan uses all its fuel slack. It runs the tank down to 7–17 whatever the capacity, so slips strand the agent.
- 32 of 33 captures (slip 0.18) happened within 2 turns of a slip, because Minimax assumed our move would land where we chose.
- The fix would be Expectiminimax (chance nodes) or more fuel slack in the plan.

**Q21. Why do you lose 90% of games?**
Mostly fuel, not the chaser: 22 of 27 losses are strandings. With slip 0, the same agent wins 30/30.

## Part D

**Q22. Why qwen3:4b-instruct instead of qwen3:4b?**
The thinking qwen3:4b reasons for 1,000–2,000 tokens before every answer. On our CPU-only laptop that took 6–14 minutes per reply
and often produced no tool call, which would have meant hours for 20 requests. The instruct build of the same model needs about
25 s per reply. The model name is in `config.yaml`.

**Q23. Why did the LLM fail on request X?**
Look it up in `results/d_errors.md`. The typical causes:
- Requests 5, 7, 12, 13, 17: it copied the numbered stop list as a required order 1→2→3→4→5 and added "avoid mud". Delivering S1
  first is fuel-impossible, so each plan was infeasible.
- Request 1: "cheapest" became `max_cost: 100`.
- Requests 19, 20: stop numbers like `[5]` instead of cells, and a "route" that jumps between non-adjacent cells.
- Request 10: it ignored the required second stop.

**Q24. What does the validation layer add?**
- It checks every argument against the instance: real stops, valid cells, terrain names, fuel range, one-way legality of routes.
  It rejects with an explanation and allows one retry.
- Success went from 10/20 to 11/20, and silently executed bad arguments from 6 requests to 0.
- It cannot catch well-formed hallucinated constraints. Only the request text tells us those are wrong.

**Q25. Map a trace to Sense–Reason–Act.**
- **Sense:** the request text and the tool observations.
- **Reason:** the Thought (one sentence the model writes).
- **Act:** the tool calls, which our Dispatcher executes in the world model.

Trace A (request 13): the Thought says "plan, then simulate", but the Act adds avoid-mud, min fuel 50 and max cost 100. The
observation is "infeasible", and the model never simulates.

## Chaser (smart), no rival, UI

**Q26. Your instance's rival type is "chaser". Why a "smart" chaser?**
It is the same rival type. A chaser with a random lair often sat on one of 41 small road/grass islands and never moved, so our
game search was barely tested.
- The smart chaser is the same road-vehicle chaser with smarter behaviour:
  - a lair near our route
  - patrol
  - 8-turn memory
  - cutting off our predicted A* path
  - anti-loop
- We did not switch to a different adversary such as the generator's "interceptor".
- Each behaviour is a config switch; all are on by default, and every Part C result uses the smart chaser.

**Q27. What does the smart chaser change in the results?**
- Plan-only never finishes and is caught 3 times in 14 of 30 games.
- Alpha-Beta finishes 3 games (draws), with 1.10 captures per game against 1.77, and only 5 "caught 3 times" losses.
- So game search makes a large difference. Its cost is fuel: strandings rise from 20 (no rival) to 22.

**Q28. What does anti-loop do, and why was it needed?**
- **The problem:** depth-limited Alpha-Beta has no memory, so "step back, step forward" can look best on every turn (the horizon
  effect). The chaser mirrored it, and positions alternated for up to 15 turns, ending in turn-limit losses.
- **The fix**, like the repetition rule in chess engines:
  - penalise search leaves that recreate one of the last 12 states, and search those moves last
  - after a 3-fold repetition, commit for 4 turns to an A* detour that makes the chaser's cell and its neighbours expensive
  - the chaser holds its position instead of mirroring
- **The result:** the longest back-and-forth run is at most 3–4 turns and there are no turn-limit losses (tested).

**Q29. Why does the robot fail even with no rival?**
Uncertainty, not search. With slip 0 it wins 100%, and the plan is optimal.
- At slip 0.18 it slips about 11 times per game. Each slip wastes about 2 moves, and under Heavy Cargo a move burns up to 6 fuel.
- So 20 of 30 games strand (33% wins at capacity 140).
- A bigger tank helps: 60% at 170, 63% at 200.
- At slip 0.30 even 200 fuel gives only 7%.

**Q30. What breaks at slip 0.5?**
- Every game is stranded (0%, 30/30, C.6). Half the moves fail, and a failed move under full cargo wastes up to 12 fuel, so the
  first leg can't be finished on 140 fuel.
- Without a rival it is the same story: the trend is already visible at 0.30 (7%).

**Q31. How are map edits validated in the UI?**
`ui_core.validate_map` rejects a stop or station that is:
- outside the grid, on an obstacle, or on the start
- a duplicate, or both a stop and a station
- not reachable both ways from the start (forward search plus a reverse-graph search, so one-way streets count)

It also checks that the whole map is still fuel-feasible (the `fuel_feasible` dominance check). If it isn't, it shows the
smallest capacity that works, for example 117. A rejected edit is never applied, and valid maps can be exported as
`config.yaml` overrides.

**Q32. Why Streamlit, and why not the HTML version?**
The brief requires Streamlit, pygame or tkinter. `app.py` is the official UI. The HTML version in `ui/` is an optional extra
that uses the same `src/ui_core.py`, so every number is computed by the same code.

## Semester project (Smart City Control Tower)

**P1. Formulate your CSP.**
- **Variables:** one per parcel, value = (vehicle, slot); one per vehicle, R_v = its recharge slot.
- **Domains:** (vehicle, slot) pairs with the slot inside the window and a vehicle that can carry the class, so (a) and (b) are
  enforced by the domains.
- **Constraints:** (c) ≤ 4 parcels per (vehicle, slot); (d) the trip depot → parcels → depot costs ≤ L = 306, using
  `api.cost`; (e) 1 charging bay = all R_v different, and no deliveries in your own recharge slot; (f) Heavy Cargo: the trip is
  fuel-feasible from a full tank with a 20% margin.

**P2. Why recharge slots and not "every trip uses the depot"?**
- With 1 bay, only 8 trips a day could use the depot: 32 places for 47 parcels, which is impossible.
- Loading between slots doesn't block the bay; a daily recharge does. That leaves 5 × 7 × 4 = 140 places.

**P3. MRV vs min-conflicts: when is each better?**
- **Daily instance (47 of 140 places):** every method solves it with 0 backtracks. Plain backtracking is even the fastest
  (0.11 s), but it hit its budget on 1 of 10 days; MRV + FC never backtracked.
- **Stress test (139 of 140 places):** backtracking drowns (MRV + FC: 433k assignments in 60 s, no solution). Min-conflicts
  repairs a full schedule down to 7 conflicts in under a minute.
- In short: MRV + FC for exact answers on comfortable instances; min-conflicts for huge, nearly full ones. Min-conflicts can't
  prove that no solution exists.

**P4. What does forward checking add over MRV alone?**
- MRV needs up-to-date domain sizes, and forward checking keeps them up to date by pruning neighbours after every assignment.
- It also detects a dead end (an empty domain) one level early, instead of deep in the tree.

**P5. Why least-loaded first as your value order?**
- It keeps trips half empty: room for later parcels, and slack for slips and delays.
- Packing trips full first stranded 13 trips on one simulated day; the greedy baseline stranded 4.

**P6. Explain explaining away with your numbers.**
- Congestion → Delay ← VehicleCondition is a v-structure.
- P(Congestion = high | Delay) = 0.565. Add "the vehicle was bad" and it drops to 0.330: the bad vehicle already explains the
  delay, so congestion becomes less likely.
- Without the Delay evidence, Congestion and VehicleCondition are independent.

**P7. Rejection sampling vs exact inference?**
- **Exact (VE)** sums the variables out: no error, milliseconds on 6 nodes.
- **Rejection sampling** draws prior samples and throws away those that disagree with the evidence. Its error depends on the
  number of **accepted** samples.
- P(Delay | public event) accepts only 2.7% of samples, so even with 100,000 samples its error (0.013) is 10× that of the other
  queries.
- Sampling only pays off when a network is too large for exact inference.

**P8. Why c' = c × (1 + λ P(delay))?**
- Risk grows with the time spent in a cell, so it multiplies the cost. P = 0 keeps the cost; P = 1 doubles it (λ ≈ 1).
- c' ≥ c, so our heuristic, computed on the c' grid, stays admissible.
- With λ = 1.01, a risky cell costs only about +0.6, less than a detour, so routes mostly change between equal-cost options.
  We show one real detour (62 → 64 plain, 81.1 → 79.8 risk-aware).

**P9. How did you learn the CPTs?**
- 5,000 runs of a hidden "true world": weather per day, rush hour = rush slot and road cell, an event zone downtown, a bad
  vehicle with a per-vehicle probability, and noisy-OR congestion and delay.
- We counted with Laplace +1. Common rows are within about 0.01–0.04 of the hidden values; rare parent combinations are noisy.

**P10. C0 / C1 / C2: what did you find?**
- **CSP (C0 → C1):** route cost −11% (8318 → 7429), and the CIs don't overlap.
- **On-time rate:** best for C2 (0.796 with disruptions, 0.877 without), but the CIs overlap after 10 days, so it is a trend.
- **Interceptions:** wide CIs, no clear order.
- Lateness comes mostly from slip + Heavy Cargo strandings and the road closure (7–8 parcels a day become unreachable).

**P11. What counts as an interception, and what is the rival swarm?**
- **Interception:** the rival reaches a vehicle that still carries parcels. That vehicle gets +30 time and the rival goes back
  to its lair; empty vehicles are not targets.
- **Rival swarm:** the rival gets 4 extra moves in slot 6, used as one sprint.

**P12. Where did the dispatcher fail?**
- **Score:** 8/10.
- **Request 1:** the LLM dropped "stop 3 first" and invented `algorithm: greedy`.
- **Request 10 ("vehicle 7"):** validation rejected it correctly, but the retry invented vehicle 1, which then ran: a
  confident, wrong action.
- **Other requests:** 7 had invented values, mostly valid but never requested (slots, weather), which validation can't catch.

**P13. Why is "deliver stop 3 first" infeasible?**
- Heavy Cargo: with all 5 parcels on board each move burns 6, and stop 3 (6, 2) is on the far side of the map from the depot.
- Our exact fuel check (`fuel_feasible`) finds no fuel-feasible plan that delivers stop 3 first from a full tank of 140, so
  `plan_route` honestly answers "infeasible".

## Live changes (be ready to do these)

- **A project value:** `config.yaml → project_overrides: {charging_bays: 2}` (or `fleet_size`, `parcels_per_day`, `risk_lambda`, `disruptions`), then `python run_all.py --quick` (results in `results/quick/`).
- **Our design knobs:** `project: {slot_length: 280, rush_slots: [2, 3], days: 5}` and so on, then the same command.

- **Slip:** `config.yaml → overrides: {slip_probability: 0.5}`, then `python src/part_c.py --quick` (about 30 s).
- **A stop:** `overrides: {delivery_stops: [...]}`, then `python src/part_b.py --quick` (about 1 min), or use the UI (`streamlit run app.py` → Map Editor view: click cells to add or remove stops and stations).
- **A twist:** `twists_enabled: heavy_cargo: false`, then `python run_all.py --quick` (about 4 min, results in `results/quick/`).
- If a changed stop sits on an obstacle, the UI and the validation layer report it; they don't crash.
