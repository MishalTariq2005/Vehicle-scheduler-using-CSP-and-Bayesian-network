# PROGRESS LOG — CS-370 OEL: Autonomous Delivery Agent

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Newest entry first. Old entries are never deleted.

---

## 2026-12-13 (local time): smart chaser is the only chaser; Streamlit UI restyle

- **Smart chaser everywhere.** `config.yaml → game:` defaults are now the smart chaser (near-route lair, patrol, 8-turn memory,
  cut-off, anti-loop). The original-chaser option is gone from the Streamlit UI, the HTML UI and `ui_core.rival_preset`.
- **Results:** the original-chaser tables (`results/c_games`, `c_node_counts`, `c_slip_replanning`, `c_weight_tuning`,
  `c_tuned_weights.json`) were removed; Part C now reports `results/smart_chaser/` (produced by `part_c_smart.py`, now the
  Part C step of `run_all.py`). `part_c.py` only writes `c_rival_upgrade` (no rival vs smart chaser, smart-tuned weights) and
  `c_no_rival`. Old files are kept outside `results/` in `.ui_backup/original_chaser_results/`.
- **Tests:** the "original outcomes unchanged" test was removed; the smart-chaser test now checks all UI seeds 0–9.
  10/10 OEL self-checks pass.
- **Docs:** `docs/part_c.md` (C.3–C.8), `docs/viva_prep.md`, `docs/report_notes.md` and `README.md` use the smart-chaser numbers.
- **UI (`app.py`):** tabs OEL, Rival Agent, Map Editor, Control Tower (live fleet map, fleet status, disruptions, schedule,
  LLM dispatcher) and Tower Editor; the sidebar (slip, fuel, rival depth, twists) also drives the control tower.

---

## 2026-12-02 (local time): PROJECT Phases 1–8 complete, fresh full run

**Fresh `python run_all.py`:** 43.7 min, 11/11 OEL self-checks and 8/8 project self-checks pass (`results/run_all_log.txt`).
Every deterministic OEL number is unchanged (A* 1,691 nodes / cost 268, BFS 41,267, Part C 8/30 wins, 85.6% pruning at
depth 6, Part D 10/20 and 11/20). Only measured times and memory moved.

**Phase 1 (Task 1 fix, `results/smart_chaser/`).**
- New tuning grid with every weight > 0: 54 settings × 12 games (same seeds and protocol). The old grid is kept as
  `c_weight_tuning_with_zero.md`; the old games, node counts and slip tables as `*_with_zero.*`.
- Best: chase 0.25, progress 1, cargo 1, fuel 1, escape 0.5. Tuning score 1.5 → 2.0.
- 30 evaluation games, old → new:
  - wins 1 → 0, draws 3 → 3, losses 26 → 27
  - captures 0.70 → 1.10 per game
  - replans 19.4 → 20.5 per game (30/30 games need replanning)
  - all within the CIs
- Slip 0: 22/30 → **30/30** wins. Depth-6 nodes: Minimax 454, Alpha-Beta 136, ordered 96 (78.9% saved).
- `part_c.tune` takes the grid as an argument; its default is the original grid, so the OEL table reproduces.
- `part_c_smart.py` is now in `run_all.py`, with a `--quick` mode.

**Phase 2 (OEL gaps).**
- `b_scenarios.md` has new rows: BFS 97,828 ± 18,240 nodes, 2,496 ms, 17,178 KB, cost 269.1 (29/30 worse than A*);
  DLS and IDS: budget hit 30/30 at 300,000 nodes (14.1 s / 11.6 s, 106 / 211 KB).
- New "Budget hit" column. Every earlier node, cost and gap number is identical.
- New figure `b_routes_compare.png` (A* 268, BFS 306, Greedy 453).

**Phase 3 (Task 2, `src/fleet.py`, `src/csp.py`).**
- L = 306 (1.2 × the farthest round trip, 255); 140 places.
- Daily: all three methods solve it with 52 assignments. Over 10 days plain backtracking fails 1/10 (budget).
- Stress: MRV+FC and plain backtracking hit their budgets; min-conflicts leaves 7 conflicts.
- Problems fixed along the way:
  - The OEL fuel check took ~200 ms on infeasible trips. Fix: a cheap concrete-route bound, then a most-fuel-first version
    (same answer, tested).
  - Cheapest-insertion value order packed trips full, which stranded 13 trips per day in the simulation. Fix: least-loaded
    first, plus a 20% fuel margin in (f).
  - A vehicle broken down for the rest of the day got an empty recharge domain. Fix: it needs no recharge slot.
  - Min-conflicts could leave a bay clash. Fix: a repair step in `control_tower.csp_schedule`.

**Phase 4 (Task 3, `src/risk.py`).**
- pgmpy 1.1.2 pinned. 5,000 true-world runs.
- P(Delay | rain, rush) 0.508; explaining away 0.565 → 0.330; rejection-sampling error 0.001–0.013 at 100k.
- **Problem:** the seeded event centre first landed on the depot. **Fix:** the event is now downtown, ≥ 6 cells from the depot.
- **Problem:** risk routes changed only to equal-cost paths. **Fix:** we report how often routes change and show the clearest
  real detour (62 → 64 plain cost).

**Phase 5 (Task 4, `src/control_tower.py`).**
- With disruptions: on-time C0 0.769 / C1 0.769 / C2 0.796; cost 8318 / 7429 / 7192. Without disruptions: 0.809 / 0.849 / 0.877.
- Speed: a day went from ~50 s to ~1–6 s, with cached heuristic tables and an admissible return-to-depot term in the heuristic.
- Rescheduling keeps each variable's old value when possible, so the slot-5 closure moved 0 planned parcels.

**Phase 6 (dispatcher).**
- 4 tools with full validation; 10 requests in `data/project_requests.json`.
- 8/10 = 80% [49, 94].
- Failures: request 1 (stop order dropped); request 10 (the retry invented vehicle 1 after vehicle 7 was rejected).
- Validation now treats "" / [] as "not given", and rejects evidence flags that a segment or cell query would ignore.

**Phase 7 (dashboard).**
- New **Control Tower** page: fleet map, animation, risk overlay with segment names, schedule (any version), timeline, log,
  dispatcher.
- Tested in Chrome (dark mode); the schedule is a themed HTML table.

**Phase 8.**
- `tests/test_project.py` has 8 checks.
- Docs: `README.md` section 0, `docs/project_csp.md`, `project_risk.md`, `project_integration.md`, `project_report_notes.md`
  (with the ethics notes), `viva_prep.md` P1–P13.

**Reminder:** the third member's name in `config.yaml` is still `<Third Member Full Name>`.

---

## 2026-12-02 (local time): PROJECT Phase 0, planner API

- New `src/api.py`:
  - `plan(start, goals, *, costs, fuel, delivered, algorithm, blocked, end)` wraps the OEL DeliveryProblem + A* (our heuristic).
  - `cost(a, b, *, costs, blocked)` returns the cheapest one-way-aware cost, from cached reverse-Dijkstra tables (one per target and cost grid).
- Risk costs and road closures work through a *view* of the World (a copy with its own cost grid and blocked cells). Why: every
  OEL function reads `world.cost` / `world.grid`, so they all respect the change with no edits to the OEL code.
- `end=` makes a route finish at a given cell (depot → parcels → depot, needed by the CSP's trip rule).
- New `tests/test_project.py`: 3 checks (A* via the API still gives 268; one-way + blocked; risk costs ≥ base, and the depot round trip). All pass.
- No OEL number changed.

---

## 2026-11-24, final (local time): clean results folder, fresh full run, grid figure in UI style

- **Removed from results/:** stale logs from earlier partial runs (b/c/d_log.txt) and the live-change test outputs
  (quick_*_log.txt, run_all_quick_log.txt, results/quick/). They were not from the final run.
- **Fresh `python run_all.py`:** 27.2 min on a slow laptop day, 11/11 self-checks pass, log in results/run_all_log.txt.
  Every deterministic number was identical to the previous run: node counts, costs, all game outcomes, the smart-chaser and
  no-rival tables, Part D and the Part E nodes. Only measured times and memory moved; the docs were updated to this run:
  - cost-map speed-ups 7.7× / 24.4× / 56.7× / 75.5× / 19.8×
  - depth-6 decision time 10.6 ms (Minimax) vs 2.1 ms (Alpha-Beta)
  - peak memory: UCS 16,389 KB, Manhattan 15,854, farthest 10,924, weighted Manhattan 10,037, IDS 167; A* 10 KB at depth 18
- **The map figure now looks like the UI grid:** `src/plot_grid.py` draws it with the shared palette (`src/ui_theme.py`) and
  the dashed optimal route.
  - It writes results/grid.png (light) and grid_dark.png (dark).
  - b_route_fuel.png uses the same drawing code.

---

## 2026-11-24, final (local time): docs synced to the last run

Every number in README.md and docs/*.md was checked against the result files of the last full run (results/*.md, 22 Nov
19:18) and the two new Part C tables (24 Nov). What was out of date and is now fixed:
- **part_a.md:** cost-map benchmark table, 8.1× / 38.6× / 29.7× / 95.1× / 31.5× (was 7.9× / 22.3× / 57.3× / 73.0× / 18.6×,
  from an earlier run), plus the explanation text.
- **part_b.md:**
  - consistency check over 185,484 edges (was 185,427)
  - peak memory: UCS 16,400 KB, Manhattan 15,864, farthest 10,936, weighted Manhattan 10,041, DLS 151, IDS 130
- **part_c.md:**
  - C.5 table gained the game-mode turns column; "about 80% of losses are strandings" (was 75%)
  - win rate without slip is 63% (was 60%)
  - C.6 slip table: 12.4 slips/game, +101 cost, +120 fuel, 17 / 28 fuel failures, 10/11 and 2/2 captures after slips, and a new
    "other replans" column
  - the "a bigger tank does not help" claim is qualified by the no-rival results
- **report_notes.md, viva_prep.md:** the same Part A / B / C numbers.
- **Checked and unchanged:**
  - Part B node counts, costs, scenarios and IDS table
  - Part C node counts, tuning and games
  - Part D (all tables)
  - Part E ablation
  - the minimum capacity of 117 (26 without Heavy Cargo, re-verified)
  - the reflex demo (out of fuel after 25 moves)
  - C.7 (smart chaser and no rival)

---

## 2026-11-24, late night (local time): smooth player, top navigation bar, LLM log box

- **Why playback was not smooth:** every turn was a Streamlit rerun that rebuilt the Plotly figure.
- **Fix:** the trace is computed once in Python, and an embedded player (`assets/player.html`, `st.iframe`) animates it with
  requestAnimationFrame and interpolation.
  - The stats and the log run inside the player too, in a fixed-height frame.
  - Measured in headless Edge: about 2.7 turns/s at 1× and the frame never moves.
- **Same player** on Route Planning (play the planned route) and LLM Dispatcher (play the LLM's route).
- **LLM log box:** request, replies, tool calls and observations as SENSE / REASON / ACT lines (`ui_core.llm_events`).
- **Navigation bar:** `st.navigation(position="top")` replaces the button row; only the open page runs.
- **Safety:**
  - The data embedded in the player has every "<" escaped, and all log text is HTML-escaped (LLM output is untrusted).
  - Empty LLM requests are refused. One accidental empty-request reply produced during testing was removed from the cache
    (back to 28 entries).
- **Code:** `ui_core.path_frames` builds playback frames and ACT lines from any planned path.

---

## 2026-11-24, night (local time): Map Editor view

- Stops and charging stations are now edited in their own **Map Editor** view instead of a collapsed sidebar box.
  - Pick what a click does (add stop / add station / remove), then click cells on the grid. Typed row/col and ✕ buttons in the
    stop and station lists also work.
  - Same validation as before (`ui_core.validate_map`). Edits apply to every view at once; reset and export are still there.
- **Tested in a real browser:** clicking (10,10) added stop S6 and the route was replanned through it. Clicking it again was
  rejected as a duplicate, and clicking (0,0) was rejected as an obstacle.
- The third member's name stays as the placeholder, at the group's request.

---

## 2026-11-24, evening (local time): Streamlit is the official UI; smart-chaser and no-rival results

**What changed and why**
- **Why:** the brief (Part E) requires a Streamlit, pygame or tkinter UI. So `app.py` (Streamlit + Plotly) is now the
  **official UI**, with the full mission-control feature set. `ui/` stays as an optional extra.
- **Shared code:** both UIs call `src/ui_core.py` (params, plans, game traces, rival node counts, LLM runs, map validation),
  so no logic is duplicated.
- **Map editor:**
  - edit stops and stations by row/col or by clicking the grid
  - validated: inside the grid, not an obstacle or the start, no duplicates, not both, reachable both ways, fuel-feasible
    (else the minimum capacity is shown)
  - reset and export as `config.yaml` overrides
- **Layout:**
  - no 100vh or overflow-hidden CSS; the page scrolls
  - the grid is a fixed 640 px Plotly figure pinned to the top
  - the log has a fixed 340 px height and scrolls inside
  - playback runs in `st.fragment(run_every=…)`
  - the four views are a segmented control, so only the active view runs on each playback tick (`st.tabs` ran all four and
    played about 3× slower)
- **Tested in headless Edge (DevTools protocol)** at 1366×768, 1920×1080 and 125% zoom, light and dark: the grid's position and
  size stayed identical on every tick of 8 s of playback.
- **Experiments (full, 30 games):** `part_c.py --rival-upgrade` (no rival / chaser original / chaser smart) and
  `--no-rival` (slip × capacity), both in `run_all.py`. The original c_*.md tables are untouched; the "Chaser (original)" rows
  reproduce C.5 exactly.
- **Tests: 11/11** (new: map validation, no-rival UI trace).
- **Dependencies:** `plotly==7.1.0` added to requirements.txt.

**Viva language**
- *Why does the smart chaser beat plan-only 30/30 but not Alpha-Beta?* Plan-only ignores it and is caught 3 times in 14 games.
  Alpha-Beta sees captures 3 moves ahead, avoids most of them, and wins 3 games; it loses on fuel spent evading.
- *Why is the robot weak even alone?* Slip + Heavy Cargo. Each slip wastes about 2 moves at up to 6 fuel each, and the
  cost-optimal plan keeps little slack. 100% at slip 0, 33% at 0.18, 7% at 0.30.

---

## 2026-11-24, later (local time): UI layout fix, no-rival mode, anti-loop, naming, balance

**Done**
- **Grid no longer moves during playback.** The canvas is sized from the width only, capped by the viewport, pinned to the top,
  and resized only when the width changes. The log has a fixed height and scrolls inside. Header chips have fixed widths.
  Checked by a pixel diff of turn 1 against the last turn: 1366x768 and 1920x1080, both themes, the legend below the grid is
  unchanged.
- **No-rival mode:** `rival_type: none` (UI: Rival = Off). The lair is still drawn, so the slip random numbers are identical;
  there is no chaser, no game search and no captures.
- **Anti-loop** (`anti_loop`, off by default = original Part C numbers; on in the smart preset):
  - repetition penalty and "repeats last" move ordering for the last 12 states
  - a near-chaser state seen 3 times in a game -> 4-turn detour around the chaser
  - the chaser holds position instead of mirroring
  - before: back-and-forth runs up to 15 and turn-limit losses; after: at most 4 on UI seeds 0-9 and no turn-limit losses
    (tested)
- **Naming:** the instance rival is a chaser. "Interceptor" is renamed to "Chaser (smart)" (`rival_type: smart`).
- **Balance** (`results/c_rival_upgrade.md`): smart chaser vs Alpha-Beta 3W/1D/6L (all 6 = fuel strandings) and vs plan-only
  0W/10L (8 caught 3 times). No rival: 5W/5L.
- **Tests:** 9/9 pass.

**Viva language**
- *What is a livelock here?* Both players keep moving, but the game state just alternates between two positions. Depth-limited
  search has no memory, so the same "step back" looks best every turn.
- *How did we fix it?* Like the repetition rule in chess engines: penalise states we have just seen, and after a 3-fold repetition
  commit to a plan that goes around the chaser.
- *Why have a no-rival mode?* It measures the cost of uncertainty alone (slip + fuel). Half the games are stranded even with no
  rival, so any further losses are the chaser's doing.

---

## 2026-11-24 (local time): Smarter rival + new mission-control UI

**Done**
- **Measured the rival problem.** Road+grass split into 41 two-way islands (largest 26 cells). In UI seeds 0, 1, 4, 7, 8, 9 the
  random lair sat on a tiny island, and the chaser never moved once.
- **New rival** in `src/simulator.py`, every part behind a `config.yaml -> game:` switch, defaults = original:
  - `lair_mode: near_route`: lair on the island closest to our A* route
  - `patrol`: cycle between the island cells nearest each stop and station
  - `memory_turns`: keep chasing our last seen position
  - `rival_type: interceptor`: drive to the earliest cell on our predicted A* plan that it reaches no later than us
- `run_game` now also records `events` (SENSE/REASON/RIVAL/ACT), `frames`, `slip_cells`, `rival_moves` and `near_turns`. It
  never touches the random generator, so the original outcomes are bit-for-bit the same (checked by a test).
- **Before/after** (`results/c_rival_upgrade.md`, 10 games per row):
  - the rival never moved in 8/10 games before, 0/10 now
  - game-mode turns rose from 2.5 to 53.7 per game
  - Alpha-Beta halves captures (1.2 vs 2.4) but still loses all 10, 4 of them on the turn limit (horizon effect)
- **New UI** in `ui/` (`python ui/server.py`):
  - standard-library JSON API + canvas front end with four tabs, light/dark themes, smooth playback, hover info, a live log,
    node charts, and an LLM tab with cached replay
  - `app.py` is kept as the fallback
- **Tests:** 7/7 pass (3 new: original outcomes unchanged, the smart lair reaches our route, the interceptor moves in the 6 dead seeds).

**Viva language**
- *Why did plan-only win as often as Alpha-Beta?* Because in most games the rival could not reach us: it lived on a road island
  cut off by mud and ford, so there was nothing to search against.
- *What does the interceptor do differently?* A chaser always targets where we ARE, so it stays one step behind. The interceptor
  runs the same A* we do, predicts where we WILL be, and goes to the first cell of our path it can reach first.
- *Why do we still lose against it?* Depth 6 means 3 moves each. Our search sees that walking past a parked rival means a capture,
  but it cannot see a detour longer than its horizon. That is the horizon effect of depth-limited search.
- *How do we know the old results are still valid?* Every new behaviour is off by default, and a test replays three seeds and
  checks that the outcome, cost, captures, moves and fuel match the values recorded before the change.

---

## 2026-11-22 21:20 (local time): Live-change robustness (post-Phase E)

**Done since last entry**
- Tested live changes:
  - fuel capacity 100
  - stop 5 moved to (10,10) together with slip 0.3
  - 4 stops instead of 5
  - start moved
  - different terrain costs
  - slip 0.5
  - depth 3
- Fixed what broke:
  - **Infeasible parameters** (for example a tank of 100) crashed the game code. Now `search.infeasible_reason()` gives a clear
    message with the minimum capacity that works (117). Parts B/C/E stop politely, `run_game` raises a clear error, and the UI
    shows a warning.
  - **Part D with changed stops:** the prompt lists the stops, so the cached replies no longer match. With `--skip-llm` it now
    skips with a message (`NotCached`) instead of stopping `run_all.py`.
  - **Self-checks** now always test the original instance (`load_params(apply_overrides=False)`), so a live change can't make
    them fail.
  - **Quick mode was too slow** (10 min with the moved stop). Now `--quick` reuses the saved tuned weights (no grid search),
    skips the ablation, and gives DLS/IDS a 60k node budget. Part B quick went from 232 s to 51 s; the whole quick run is about
    3 min.
- `config.yaml`: a temporary edit had broken the "—" in its first line (PowerShell read the file with the wrong encoding). Fixed.
- `README.md`: added the table of every variable that can be changed.

**Key numbers (live-change example: stop 5 → (10,10), slip 0.3)**
- New optimal cost 260 (69 moves). A* ours 1,558 nodes, UCS 68,138. 10/10 games stranded at slip 0.3.

**Problems / decisions**
- Runtimes on this laptop vary up to 2–3× between runs (other apps running). Node counts and costs don't change, so the report
  compares nodes and quotes ms only as indicative.

---

## 2026-11-22 19:30 (local time): Phase E (Integration) complete. Overall 100%

**Done since last entry**
- `app.py` (Streamlit):
  - grid with route, agent and chaser markers; fuel gauge + fuel chart; charging stations; legend
  - choice of 8 planners; slip / capacity / twist switches / stops can be edited live; "Play one game" vs the chaser with a
    turn slider
  - stamp at the top and bottom of every screen; invalid stops give a clear error
  - tested with Streamlit `AppTest`: default plan, playing a game, switching to BFS, Heavy Cargo off. No exceptions.
- `run_all.py`: one command for every table and figure.
  - full run **11.3 min** (verified: all steps OK, tests 4/4)
  - `--quick` takes about 4 min and writes to `results/quick/`, so it never overwrites the report results
  - `--llm` calls Ollama for uncached replies
- `src/part_e.py` + `results/e_ablation.*`: heuristic ablation over 30 scenarios. `heuristics.nearest_only` added.
- `config.RESULTS` (env `OEL_RESULTS`) decides where every output goes.
- `README.md` (setup, Ollama, how to run, live parameter changes, structure), `docs/report_notes.md` (all numbers, failure
  analysis, ethics and reflection draft), `docs/viva_prep.md` (25 questions + live-change drill). `requirements.txt`: + streamlit.

**What is happening and why (viva language)**
- *Ablation:* we removed one part of our heuristic at a time.
  - without the MST, A* needs 16.8× more nodes
  - without true one-way-aware costs, 36×
  - without the Heavy-Cargo fuel check, 1.6×

  All variants still find the optimal plan; only the speed changes. So the MST is the most important part.
- *Why quick results go to their own folder:* in the viva we rerun with a changed parameter. That must not destroy the numbers
  quoted in the report.

**Key numbers (final, re-verified after the full run)**
- B: optimal 268; A* ours 1,691 nodes. 30 scenarios: 2,625 ± 1,083 against UCS 122,163.
- C: depth 6 pruning 85.6% (ordered) against 80.0% (unordered). Tuned agent W/D/L 27/3/70%.
- D: direct 20/20, LLM 10/20, LLM + validation 11/20.
- E: ablation 1.00× / 1.61× / 16.8× / 36×.

**Problems / decisions**
- A first `run_all --quick` overwrote the full results. Fixed with `results/quick/`, and the full results were regenerated.

**Still to do by the group**
- Put the third member's real name in `config.yaml → members`, then run `python run_all.py` so every stamp is correct.
- Write the IEEE report from `docs/report_notes.md`, and practise `docs/viva_prep.md`.

---

## 2026-11-22 18:50 (local time): Phase D (LLM dispatcher) complete. Overall ≈ 75%

**Done since last entry**
- **Model switched to `qwen3:4b-instruct`** (the non-thinking Qwen3-4B). The thinking `qwen3:4b` needed 6–14+ min per reply on our
  CPU-only laptop, so 20 requests would have taken hours. The old model was deleted (`ollama rm qwen3:4b`) at the group's request.
  `config.yaml → llm.model` / `llm.think` switch it back.
- System prompt shortened to the minimum. Tool descriptions are one line each. Replies capped at 512 tokens.
- Full run: 20 requests in about 15 min (about 25 s per reply). Replies are cached in `data/llm_cache.json`, so
  `python src/part_d.py --skip-llm` reruns everything instantly.
- The judge now separates "hallucinated constraints" (well-formed arguments the user never asked for) from "ignored constraints".
- Results: `results/d_comparison`, `d_requests`, `d_errors` (.md/.csv), `d_traces.md`, `data/llm_runs.json`. `docs/part_d.md` completed.
- Tests 4/4 pass.

**What is happening and why (viva language)**
- *The LLM only translates; our planner plans.* So when the LLM fails, it is always because of the arguments it passed, never
  because the route itself is wrong.
- *Biggest failure (15 of 20 requests had invented arguments):* the small model fills in every optional field (for example
  "max cost 100" for "cheapest route"), copies the numbered stop list as a required order (1→2→3→4→5, which is fuel-impossible),
  and writes stop numbers like [5] instead of cells [13,13].
- *Validation layer:* catches malformed arguments (not a stop, not a cell, bad names, a route against a one-way street) and
  sends the error back for one retry. It fixed request 15 (a made-up stop), and made 3 lucky successes correct for the right reason.
  It cannot catch well-formed hallucinated constraints, because only the request text shows they are wrong.

**Key numbers**
- Success: direct planner **20/20**, LLM **10/20 (50%)**, LLM + validation **11/20 (55%)**.
  Tool calls/request: 1.10 / 1.20 / 1.50. LLM calls/request: 0 / 1.00 / 1.30.
- Silently executed bad arguments: 6 without validation, 0 with it.

**Problems / decisions**
- CPU-only inference was the bottleneck. Decisions: instruct model, short prompt, one reply per request, shared first reply for
  both modes, cache, at most one retry.
- The traces have no `<think>` block (the thinking model was removed). Instead, the trace prompt asks for one sentence of
  reasoning, which is recorded as the Thought.

**Next**
- Phase E: Streamlit UI, run_all.py, experiments with CIs + ablation + failure analysis, README, report notes, viva prep.

---

## 2026-11-22 17:55 (local time): Phase D in progress. Overall ≈ 65%

**Done since last entry**
- Installed `langchain-ollama` (requirements.txt updated). Ollama runs qwen3:4b, **CPU only, about 1–3 min per reply**.
- `src/llm_agent.py`: Dispatcher with 3 tools (`plan_route`, `check_fuel_feasibility`, `simulate`), validation layer
  (`check_args`), "naive" mode (`coerce`), LLM wrapper with a disk cache, Sense-Reason-Act loop (`run_request`).
- `src/search.py`: `DeliveryProblem` gained dispatcher constraints: required stop order, minimum final fuel, soft
  avoid-terrain penalty.
- `data/requests.json`: 20 requests with their correct tool calls. `src/part_d.py`: judge, direct planner, both LLM modes, reports.
- `docs/part_d.md`: set-up, tools, requests and validation sections written.
- The full LLM run is in the background (about 20 replies plus retries).

**What is happening and why (viva language)**
- *The LLM never plans by itself:* it only translates the request into tool calls. Our own A* does the planning. This is safer
  and checkable.
- *Validation layer:* before running a tool we check the LLM's arguments against the real instance (real stops, grid cells,
  terrain names, fuel range, one-way legality of routes). Without it, a made-up stop like (5,5) is silently dropped, and the user
  gets a plan that ignores their request without being told.
- *Why "avoid mud" is soft:* on our map, every terrain type is the only way to reach some stop, so a hard ban has no solution.
  The penalty makes A* use as few avoided cells as possible.
- *Instance facts the dispatcher must respect:* only stop 5 can be delivered first (fuel). The cost can't go below 268.

**Problems / decisions**
- CPU-only inference. *Decisions:* one reply per request, both modes share the first reply, cached replies, at most one retry.
- First request set: 12 of 20 truths were "infeasible", because of the tight fuel and the hard avoid. *Decision:* soft avoid,
  and requests rebalanced to 16 feasible, 3 infeasible and 1 invalid.

**Next**
- Collect the LLM results, fill in the docs/part_d.md results and traces, then the Phase D summary.

---

## 2026-11-22 17:45 (local time): Phase C (Rival agent) complete. Overall ≈ 60%

**Done since last entry**
- Sped up Part C from about 25 min to **62 s** (full) / 29 s (`--quick`):
  - A* plans are cached per state. A plan never depends on the chaser or the weights, so repeated games reuse it.
  - Tuning uses 12 games per setting.
  - Final evaluation uses 30 games per agent (the brief asks for 30+).
- Tuning now uses a relentless chaser (sight 99), so every tuning game has encounters. The tuning score also breaks ties by
  captures and then mean cost.
- `docs/part_c.md` completed: rules, reduced game, algorithms, evaluation function, all results, deterministic-assumption analysis.
- Results: `results/c_node_counts`, `c_weight_tuning`, `c_games`, `c_slip_replanning` (.md/.csv), `c_node_counts.png`,
  `c_tuned_weights.json`.
- `tests/test_core.py`: 4/4 pass, including Alpha-Beta = Minimax.

**What is happening and why (viva language)**
- *Alpha-Beta vs Minimax:* same answer (checked 40/40 positions), but Alpha-Beta skips branches the opponent would never allow.
  At depth 6 it visits 112 nodes instead of 781 (−85.6%).
- *Why our ordering adds only a little:* each position has just 2–4 legal moves because walls and one-way streets remove the rest,
  so even unordered Alpha-Beta often finds a good move early. And "flee first" is not always the best move.
- *Why the tuned weights are 0 for chase, fuel and escape:* inside the 6-move-deep tree, "getting caught" is already a −1000
  terminal value, so the agent avoids captures whatever the weights are. Extra chase weight only adds unnecessary detours
  (cost 351 against 293) with no fewer captures. **Depth made the hand-made safety features redundant.** This is an honest
  negative result.
- *Why most games are lost:* fuel. Every slip under full cargo wastes up to 12 fuel, and all 17 strandings happen before the
  3rd delivery. Without slip, the same agent wins 60%.
- *What the deterministic assumption gets wrong:*
  - plans have no fuel slack, so slips strand the agent
  - 10 of 12 captures happen within 2 turns of a slip, because Minimax assumed the move would succeed
  - replanning with a hard reserve caused thrash
  - Expectiminimax (chance nodes for slips) would be the correct model

**Key numbers**
- Node counts at depth 2/3/4/5/6: Minimax 13/39/102/291/781. Alpha-Beta ordered 9/21/40/67/112 (saved 26/44/61/77/86%).
- 30 games, tuned Alpha-Beta: **W 27% [14,44], D 3% [1,17], L 70% [52,83]**, 0.37 captures/game.
  Plan-only: same W/D/L, but 0.53 captures/game and 5 against 3 "caught 3 times" losses.
  No fuel reserve: W 20%.
- Slip 0 / 0.18 / 0.3 / 0.5 gives wins of 60% / 27% / 7% / 0%. At 0.18: 13.7 replans/game, +104 cost, +121 fuel per finished game.

**Problems / decisions**
- Several rule iterations were needed (unbeatable chaser, fuel thrash), all documented in docs/part_c.md and the
  previous entry.
- The user asked for less run time, so final games were reduced from 40 to 30 and tuning to 12 games per setting.
- The chaser's sight is 7 in evaluation games and 99 in tuning games, on purpose (see docs/part_c.md C.4).

**Next**
- Phase D: LLM dispatcher (Ollama qwen3:4b, tools plan_route / simulate / check_fuel_feasibility, 20 requests, validation layer).

---

## 2026-11-22 17:20 (local time): Phase C in progress (30-minute checkpoint). Overall ≈ 50%

**Done since last entry**
- `src/game.py`:
  - reduced game (agent vs chaser, played in an 11×11 window around our agent, only when the chaser is ≤ 5 moves away)
  - from-scratch `minimax`, `alphabeta`, our `order_children`, our 5-feature `evaluate`
  - `AgentGame` (we are MAX) and `ChaserGame` (the chaser is MAX of its own "catch them" utility)
- `src/simulator.py`:
  - slip (perpendicular, p = 0.18), chaser policy (Alpha-Beta near, pursuit in sight, return to lair otherwise)
  - capture rule, replanning after every slip
  - robust A* (`plan_from`)
- `src/search.py`: `fuel_feasible()` (fast yes/no dominance check), plus `reserve` / `done` / `fuel` options on `DeliveryProblem`.
- `src/part_c.py`: node counts, weight grid search, 40 games per agent, slip sweep. `config.yaml` now has a `game:` section.
- `tests/test_core.py`: added "Alpha-Beta returns the same value and move as Minimax".

**What is happening and why (viva language)**
- *Why a reduced game:* the full game state is (our cell, chaser cell, deliveries, fuel), about 273 × 273 × 32 × 141 ≈ 336 M
  states. That is far too many for game search. So we search only when the chaser is close, only inside a window around us,
  and only 6 plies deep. The leaves are scored by our evaluation function.
- *Our evaluation function:* chaser distance (safety), remaining-cost estimate (our Part B heuristic, keep progressing),
  parcels on board (rewards deliveries; Heavy Cargo makes each parcel cost fuel), fuel slack before we must refuel,
  and the number of escape moves (dead ends and one-way corridors are traps).
- *Design iterations (decisions made, all documented):*
  1. The first chaser (equal speed, any terrain, hunts forever) won almost every game. Our agent was caught or ran dry while
     fleeing. *Decision:* the chaser is a road vehicle (road + grass only) with a sight radius of 7.
     *Why:* with an unbeatable rival, the evaluation function has nothing to tune.
  2. Running dry inside the game tree is now a terminal loss, using the Part B fuel dead-end check.
  3. **Key finding: deterministic plans are always fuel-tight.** The cost-optimal plan runs the tank down to 7–17 whatever the
     capacity (we tried 140, 159, 170 and 180). So slips strand the agent, and a bigger tank doesn't fix it.
     *Decision:* the replanner prefers a plan that keeps up to 36 fuel in reserve.
  4. **Replanning thrash:** with a hard reserve, every slip made the planner drive back to the station it had just left, because
     any reserve can be met by refuelling. Games cost about 600 instead of about 270. *Fix:* accept a reserve plan only if it costs
     ≤ 24 more than the optimal plan.
  5. Infeasible A* searches were slow (exhausting about 1.2 M states). *Fix:* run a cheap dominance check `fuel_feasible()` first.

**Key numbers so far**
- Node counts (40 real positions): Minimax 803 nodes at depth 6. Alpha-Beta 172 (−78.5%) without ordering, **119 (−85.2%)**
  with our ordering. Value and move are identical in 40/40 positions.
- With slip 0 the agent wins 15/24 tuning games. With slip 0.18, most games end "stranded" (fuel).

**Next**
- Full Part C run is in progress (tuning, 40 games × 4 agents, slip sweep). Then `docs/part_c.md` and the Phase C summary.

---

## 2026-11-22 16:45 (local time): Phase B (Route planning) complete. Overall ≈ 40%

**Done since last entry**
- Full Part B run finished (about 12 min). Tables: `results/b_main`, `b_scenarios`, `b_h_quality`, `b_consistency`,
  `b_ids_vs_astar`, `b_twist_effect` (.md + .csv). Figures: `b_route_fuel.png`, `b_nodes_expanded.png`, `b_ids_vs_astar.png`.
  Everything is stamped.
- `docs/part_b.md`: formulation, our heuristic, **admissibility proof**, consistency argument + empirical test,
  all result tables, weighted A* gap, IDS vs A* under a memory limit.
- `python src/part_b.py --quick` skips the 30-scenario sweep and takes **55 s**, for live viva changes.
- `tests/test_core.py`: all 3 checks pass. `scipy` added to `requirements.txt`.

**What is happening and why (viva language)**
- *UCS / Greedy / A* / weighted A* are one function* (`best_first`) with different priorities: g, h, g+h, g+w·h.
  This shows the only difference between them is the order in which nodes are expanded.
- *BFS is not optimal here:* it finds the fewest **moves** (68), but terrain costs differ, so the cheapest plan has 70 moves
  and costs 268, while BFS's plan costs 306.
- *Why IDS fails on the full problem:* the plan is 70 moves deep. IDS re-searches all shallower levels every time and the
  number of paths grows exponentially, so it hits the 300k node budget. But it only ever stores its current path
  (about 20 states), which is why it still works under a memory limit where UCS and A*-Manhattan fail.
- *Path-based cycle check with fuel:* we skip going back to the same (cell, deliveries) unless we now have MORE fuel.
  This cut IDS nodes 30× at depth 12.
- *Weighted A*:* multiplying h by w > 1 makes it inadmissible. It searches more greedily, expands fewer nodes and returns a
  worse plan (bounded by w × optimal).
- *Heavy Cargo changes the plan:* with it, A* delivers S5 first and refuels next to it before going to S1. Without it, S1 goes first.

**Key numbers**
- Instance: optimal 268. A* ours 1,691 nodes / 559 KB. UCS 57,121 / 16.4 MB. Manhattan 44,290. Farthest 37,074.
- 30 scenarios: A* ours **2,625 ± 1,083** nodes against UCS 122,163 ± 18,985 (**47× fewer**). Same optimal cost in 30/30.
- h(start)/C*: ours 0.79, farthest 0.17, Manhattan 0.06. Consistency: 0 violations in 185k edges.
- Fuel-check ablation: −38% nodes (4,222 → 2,625).
- Weighted A*: instance w=1.2 gives 274 (+2.2%). 30 scenarios w=5 gives −55% nodes, +7.0% cost, worse in 28/30. Greedy +64%.
- IDS vs A*: under a 300-state memory limit, UCS fails from depth 10 and A*-Manhattan from depth 14, while IDS succeeds up to
  depth 18 (185k nodes).
- Twist effect: all on 268. Heavy Cargo off 228. One-way off 267. Fuel off 228.

**Problems / decisions**
- The DLS/IDS node budget is 300k, otherwise they would run for hours on the full problem. This is reported as "node_limit"
  instead of being hidden.
- The IDS vs A* comparison uses single-stop sub-problems of depth 4–18 (seeded). *Why:* IDS only finishes on short problems,
  and that is exactly the behaviour we need to show.
- Baselines use Manhattan × 2 (min terrain cost), as the brief suggests. Our heuristic uses true one-way-aware costs, which is
  most of why it wins.
- Runtime is measured with tracemalloc on, so absolute ms values include its overhead. The overhead is the same for all
  algorithms, so the comparisons stay fair.
- Scenarios that place a stop in a one-way dead end are allowed. This is what exposed the goal-state bug.

**Next**
- Phase C: reduced game vs the chaser (local window), Minimax + Alpha-Beta with move ordering, slip simulator with
  replanning, our evaluation function + weight grid search, 30+ games with CIs.

---

## 2026-11-22 16:41 (local time): Phase B in progress (30-minute checkpoint). Overall ≈ 30%

**Done since last entry**
- `src/search.py`:
  - `DeliveryProblem` (state = position, frozenset of delivered stop indices, fuel)
  - BFS, generic best-first (UCS / Greedy / A* / weighted A*), recursive DLS with path-based cycle check, IDS
  - `measure()` for runtime and tracemalloc peak memory
- `src/heuristics.py`:
  - one-way-aware true-cost tables (reverse Dijkstra)
  - **our heuristic** (nearest stop + MST + fuel dead-end check), plus the Manhattan×2 and farthest×2 baselines
  - consistency and admissibility checks
- `src/report.py`: t-based CIs, Wilson intervals, stamped md/csv tables. Added `scipy` to the dependencies.
- `src/part_b.py`: all Part B tables and figures. `world.make_scenarios()` gives 30 seeded scenarios.
- `tests/test_core.py`: the smallest checks (one-way rule, burn rule, A* = UCS cost, BFS = IDS moves).

**What is happening and why (viva language)**
- *State = (position, delivered set, fuel):* position says where we are, the delivered set says what is left,
  and fuel says whether we can still get there. Parcels on board = 5 − |delivered|, so Heavy Cargo needs no extra variable.
- *Our heuristic:* "cheapest true cost to the nearest undelivered stop" + "MST over the undelivered stops".
  It is admissible because any remaining route must first reach some stop (≥ the nearest) and then connect all the
  others (any path through them is a spanning tree, so it costs ≥ the MST). Fuel detours only add cost.
  The fuel check returns ∞ only when the agent provably cannot reach any station or stop, and such states really are dead ends.
- *Bug found and fixed:* the fuel check marked *goal* states as dead when the last stop was at the end of a
  one-way dead end (for example (19,11)). Fix: a goal state is never dead. Found because 3 of the 30 scenarios returned "no solution".

**Key numbers so far (instance fb8c20d6)**
- Optimal cost **268** (70 moves), order S5 → S1 → S3 → S2 → S4, 2 station visits. Without Heavy Cargo: 228, order S1 first, 1 station visit.
- A* ours expands 1,691 nodes. A* ours without the fuel check: 2,933. Farthest: 37,074. Manhattan: 44,290. UCS: 57,121.
- 0 consistency violations over 185k edges. h(start)/C* = 0.79 for ours, 0.06 for Manhattan.

**Next**
- Finish the full Part B run, write `docs/part_b.md` (proof, tables, weighted A* gap, IDS vs A*), and do the Phase B summary.

---

## 2026-11-22 16:10 (local time): Phase A (World model) complete. Overall ≈ 17%

**Done since last entry**
- `src/world.py` extended with:
  - `build_cost_map` (vectorised) and `build_cost_map_loop` (pure Python)
  - a `World` class that loads all parameters and applies the twist on/off flags in one place
  - `burn()` for the Heavy Cargo fuel rule
  - `steps_to()`, a reverse BFS that respects one-way streets
  - `reflex_agent_demo()`
- New: `src/costmap_bench.py` → `results/costmap_benchmark.md` / `.png` (stamped).
- New: `docs/part_a.md` (benchmark, PEAS, environment classification, agent type).
- Third member's name kept as a placeholder, as the group asked.

**What is happening and why (viva language)**
- *Vectorised cost map:* the terrain grid stores 0–3. We keep a small table `[2,4,6,9]` and write
  `table[grid]`. NumPy uses every cell's value as an index into the table in one C-level loop, instead of
  Python running an if/else 400 times. Obstacles (−1) become infinity using `np.where`.
- *Why the speed-up is "only" about 8× on our grid:* 400 cells is tiny, so most of the time is the fixed cost of calling NumPy.
  On bigger grids the speed-up reaches about 70×. At 500×500 it drops to about 19× because the temporary arrays no longer
  fit in the CPU cache.
- *Cost convention:* moving into a cell costs that cell's terrain value.
- *Environment classification in one breath:* fully observable (no fog), stochastic (slip 0.18) and
  strategic (chaser), sequential (fuel and Heavy Cargo make early choices matter later), dynamic (the chaser moves,
  though the map is static), discrete, and multi-agent competitive.
- *Agent type:* utility-based on top of a goal-based planner. The goal is "deliver all 5 without running dry",
  but we also trade off cost, fuel safety margin and capture risk, which needs a utility (score).
- *Why a reflex agent fails:* we actually ran one ("always step toward the nearest stop"). It delivered stop 1, then
  **ran out of fuel after 25 moves**, 3 moves away from a station. It has no lookahead, so it never decides to refuel.

**Key numbers**
- Speed-up: 7.9× (20×20, ours), 22× (40×40), 57× (100×100), 73× (200×200), 19× (500×500).
- Free cells: 273 of 400.
- Reflex agent: delivered 1/5, out of fuel at (15,14) after 25 moves.

**Problems / decisions**
- Benchmark timings vary about ±10% between runs. *Decision:* report best of 7 repeats, the standard practice with timeit.
- Bigger grids are made by tiling our own grid (`np.tile`). *Why:* only the size changes and the terrain mix stays the same, so the
  comparison is fair.
- When the fuel twist is switched off, the tank is "infinite" (10⁹) and the burn is 0. *Why:* the same planner code then works
  unchanged with any combination of twist flags.

**Next**
- Phase B: Problem class with state (pos, delivered, fuel), BFS/UCS/DLS/IDS/Greedy/A*, our MST heuristic plus
  2 baselines, admissibility proof and consistency check, weighted A*, IDS under a memory limit.

---

## 2026-11-22 16:04 (local time): Phase 0 (Setup) complete. Overall ≈ 7%

**Done since last entry**
- Read the assignment PDF (Parts A–E, rubric, viva rules).
- Created the virtual environment `.venv` and installed numpy, matplotlib and PyYAML (`requirements.txt`).
- Ran `python oel_instance.py 470427 467741 486743`. The output matches the expected instance exactly:
  id `fb8c20d6`, 20×20 grid, road=2 grass=4 mud=6 ford=9, density 0.278, start (2,18),
  stops (17,18) (4,4) (6,2) (3,7) (13,13), chaser, slip 0.18, depth 6, twists fuel + one-way.
  This also saved `grid_fb8c20d6.npy`.
- New files: `config.yaml`, `src/config.py`, `src/world.py`, `src/make_instance_json.py`,
  `src/plot_grid.py`, `instance.json`, `results/grid.png`, `docs/twists.md`.

**What is happening and why (viva language)**
- *Why instance.json + config.yaml?* `instance.json` is "the world as generated". `config.yaml` is
  "what we want to change". The code only reads parameters through `load_params()`, which loads the JSON
  and then applies the `overrides:` from YAML on top. So if the instructor says "make slip 0.5",
  we change one line in config.yaml and rerun. Nothing is hard-coded.
- *How twist parameters are made:* the generator gives only the twist names, so we create a random
  generator seeded with a hash of our sorted CMS IDs plus the word "twists". The same IDs always give the same
  stations, capacity and one-way streets. This is reproducible and unique to our group.
- *One-way rule:* you may not move against the arrow of the cell you leave or the cell you enter.
  Side moves are allowed. All moves come from one function, `neighbors()`, so every planner
  automatically respects one-way streets.
- *Why fuel must be in the search state:* standing at the same cell with the same deliveries but
  with 10 fuel instead of 100 is a different situation. With 10 fuel you may not reach the next stop.
  If fuel were not in the state, the search would treat the two as the same and could return a plan that
  runs dry.
- *Why the solvability check can drop fuel from its state:* for a yes/no "is it solvable?" question, more fuel is
  never worse at the same (cell, deliveries). So we keep only the best fuel for each pair. This is
  the *dominance* idea, and it makes the check run in milliseconds.

**Key numbers**
- 4 charging stations: (13,8) (11,12) (14,12) (9,12).
- Capacity: drawn 85 (infeasible), exact minimum 117, **used 140** (= 1.2 × minimum).
- 5 one-way corridors / 17 cells. None had to be rejected, and all key cells can still reach each other in both directions.
- Minimum tank: 117 with all twists, **26 without Heavy Cargo** (Heavy Cargo makes fuel about 4.5× tighter),
  247 without stations, 117 without one-way streets (our corridors are off the critical route).

**Problems / decisions**
- The drawn capacity of 85 could not solve the instance. *Decision:* capacity = max(drawn, 1.2 × min feasible).
  *Why:* it is guaranteed solvable, and the 20% buffer covers the extra moves caused by slip 0.18.
- One-way semantics. *Decision:* block only moves against the arrow, allow side entry and exit. *Why:* this
  is realistic and keeps the city connected. Blocking side entry would cut off too many cells.
- Goal = all 5 stops delivered. There is **no requirement to return to the depot**, because the brief doesn't ask for it.
  This can be changed later if the group wants it.
- Bash could not see the venv (OneDrive sandbox), so all commands are run through PowerShell.
- **Third member's full name is still a placeholder** in config.yaml. Fill it in before submitting.
- The repo-level `CLAUDE.md` in the home folder describes an unrelated React project, so it was ignored.

**Next**
- Wait for approval of the project structure, then Phase A (vectorised cost map + benchmark, PEAS, environment classification).
