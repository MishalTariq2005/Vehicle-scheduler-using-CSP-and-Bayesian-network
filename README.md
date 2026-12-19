# CS-370 OEL: Autonomous Delivery Agent under Uncertainty and Competition

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

**Instance:** `fb8c20d6`, from `python oel_instance.py 470427 467741 486743`.
- 20×20 grid; terrain costs road 2, grass 4, mud 6, ford 9
- start (2,18); stops (17,18) (4,4) (6,2) (3,7) (13,13)
- rival: **chaser** with search depth 6; slip probability 0.18

**Twists:**
- fuel limit with 4 charging stations (capacity 140)
- one-way streets (5 corridors)
- our own twist, **Heavy Cargo**: fuel per move = 1 + parcels still on board

## 0. Semester project: Smart City Delivery Control Tower

The OEL code is the core of the project; every project task calls it through `src/api.py`
(`plan(start, goals, ...)` and `cost(a, b, ...)`). Project instance (`python oel_instance.py --project 470427 467741 486743`,
stored in `instance.json → project_extension`): fleet 5, capacity 4, V1 [standard, fragile], V2/V3 [standard, fragile, hazmat],
V4 [standard, hazmat], V5 [standard]; 47 parcels/day, 139 in the stress test; 8 slots, windows 2 slots wide, 1 charging bay;
extra risk causes public_event and vehicle_condition; λ = 1.01; disruptions slot 3 rush_parcel (4), slot 5 road_closure
(segment 3 = west), slot 6 rival_swarm (4).

| Task | Command | Output | Docs |
|---|---|---|---|
| 1 Rival (all 5 weights > 0) | `python src/part_c_smart.py` | `results/smart_chaser/` | `docs/part_c.md` C.8 |
| 2 Fleet CSP | `python src/project_csp.py` | `results/project/csp_*`, `schedule_day.*` | `docs/project_csp.md` |
| 3 Risk network | `python src/project_risk.py` | `results/project/bn_*`, `risk_route_*` | `docs/project_risk.md` |
| 4 Control tower C0/C1/C2 | `python src/project_integration.py` | `results/project/configs*`, `day_log.md`, `disruption_timeline.md` | `docs/project_integration.md` |
| 4 Dispatcher (4 tools) | `python src/project_dispatcher.py [--skip-llm]` | `results/project/dispatcher_*` | `docs/project_integration.md` |
| Everything (OEL + project) | `python run_all.py` (`--quick` for a live viva change, `--llm` to call Ollama for uncached replies) | `results/` | |
| OEL only (OEL viva live change, ~4 min) | `python run_all.py --quick --oel-only` | `results/quick/` | |
| Project self-checks (8 tests) | `python tests/test_project.py` | | |

**Control Tower page:** `streamlit run app.py`, then the **Control Tower** tab in the top bar. It shows the 5 vehicles (own
colours) and their trails for the chosen day / configuration / slot, the same smooth player as the OEL tab (Run / Step / speed / turn slider; trucks glide between cells) of the
vehicles and the rival, the P(delay) heat map with the 4 segment names, closed roads, the stat cards, the disruption timeline,
the slot's SENSE / REASON / ACT / RIVAL log, the vehicle × slot schedule (any version: start of day or after each reschedule)
and the 4-tool dispatcher (cached replies, or live with Ollama).

**Project values you can change in `config.yaml`:**
- `project_overrides:` changes the instance's project values one key at a time: `fleet_size`, `vehicle_capacity`,
  `vehicle_capabilities`, `parcels_per_day`, `stress_test_parcels`, `horizon_slots`, `time_window_width_slots`,
  `charging_bays`, `risk_lambda`, `disruptions`, `special_parcel_classes`.
- `project:` our design choices: `depot`, `slot_length` (null = 1.2 × farthest depot round trip = 306), `slot_margin`,
  `standard_share`, `days`, CSP budgets (`csp_max_assignments`, `csp_max_seconds`, `mc_max_steps`, `mc_restarts`),
  `bn_runs`, `rush_slots`, `event_radius`, `delay_factor`.
- Then `python run_all.py --quick` (results go to `results/quick/`).

pgmpy (pinned in requirements.txt) is used only to build the network and for exact inference. Search, Minimax, Alpha-Beta,
backtracking, MRV, forward checking, min-conflicts and rejection sampling are our own code.

## 1. Setup (Windows, Python 3.12)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Starting Ollama (Part D only)

1. Install Ollama from https://ollama.com and start it: open the Ollama app, or run `ollama serve` in a terminal.
2. Download the model once: `ollama pull qwen3:4b-instruct`.
3. Check that it is running: `ollama list`, or open http://localhost:11434.

If Ollama is not running, `src/part_d.py` stops with: *"Cannot reach Ollama … start Ollama first"*.
All 20 LLM replies are cached in `data/llm_cache.json`, so `run_all.py` and `part_d.py --skip-llm` work **without** Ollama.

## 3. How to run

| What | Command | Time on our laptop |
|---|---|---|
| **Official UI (Part E)** | `streamlit run app.py` | opens http://localhost:8501 |
| Everything (all tables and figures go to `results/`) | `python run_all.py` | 15–30 min (27 min on our last run) |
| Everything, fewer games, no tuning/ablation (goes to `results/quick/`) | `python run_all.py --quick` | about 3–5 min |
| Also call Ollama for uncached LLM replies | `python run_all.py --llm` | + about 25–80 s per new reply |
| Part C vs the smart chaser: node counts, tuning, 30 games per agent, slip sweep | `python src/part_c_smart.py [--quick]` | `results/smart_chaser/` |
| No rival vs smart chaser + robot without a rival (slip × capacity) | `python src/part_c.py [--quick]` | about 3 min (`results/c_rival_upgrade.md`, `results/c_no_rival.md`) |
| One part only | `python src/part_b.py [--quick]`, `src/part_d.py [--skip-llm]`, `src/part_e.py [--quick]` | |
| Self-checks (10 tests) | `python tests/test_core.py` | 20–90 s |
| Optional HTML version of the UI (not the official one) | `python ui/server.py` | opens http://127.0.0.1:8050 |

Every table (`.md` + `.csv`), figure, console log and UI screen prints the group stamp.

## 4. The official UI: `streamlit run app.py`

```powershell
.venv\Scripts\activate
streamlit run app.py
```

The brief asks for a Streamlit, pygame or tkinter UI. **`app.py` (Streamlit) is our official UI.** `ui/` is an optional extra
(HTML/JS), and both call the same functions in `src/ui_core.py`.

**Layout ("mission control").**
- **Navigation bar at the top:** OEL (route planning) / Rival Agent / Map Editor / Control Tower / Tower Editor. Only the open page runs.
- **Header:** title, every member's full name and CMS ID, and a 🌙 Dark toggle.
- **Sidebar:** the controls.
- **Bottom:** the verification stamp from `World.stamp`.

**Smooth playback (OEL, Rival Agent and Control Tower).**
- Python computes the whole trace once (`run_game` or the planner's path).
- An embedded player (`assets/player.html`) animates it in the browser: the robot (truck icon) and the chaser (car icon) glide between cells, with no
  server round trip per turn.
- **Controls:** Run/Pause, Step, Reset, speed (0.5×–8×) and a turn slider. Keyboard: space = run/pause, ← → = step.
- **Inside the player:**
  - the grid
  - stat cards: path cost, fuel left / capacity, nodes, slips / replans
  - a fixed-height log with its own scrollbar
- **The player has a fixed height**, so the page never moves during playback.

**Pages.**
- **Rival Agent:** one `run_game`, played back with the live SENSE / REASON / RIVAL / ACT log (slips, replans, game-mode
  triggers, chaser modes, captures, refuels, deliveries, "loop detected").
- **OEL:** the chosen Part B planner's route, played back step by step. Its log starts with the planner's result
  (cost, moves, nodes, runtime, peak memory). Below it: the fuel-along-route chart and the planner metrics.
- **Map Editor:** see below.
- **Tower Editor:** change the Control Tower's fleet (vehicles, what each can carry, capacity) and day (parcels, charging bays, slots, time window, λ, disruptions). Checked, then applied to the Control Tower page and its dispatcher; the expander shows the same change as `config.yaml` `project_overrides`.

**The grid.**
- The real 20×20 instance: terrain colours, obstacles, one-way arrows, charging stations ⚡, depot D, stops S1–S5 (delivered
  stops turn green with ✓).
- The dashed planned path, the travelled trail, the chaser's recent trail (fading dots) and slip markers (!).
- Hover shows (row, col), terrain, cost, and stop / station / one-way.

**Controls (sidebar).**
- Planner, agent mode near the rival (Alpha-Beta / Minimax / Plan only), slip, fuel capacity, rival search depth, game seed.
- **Rival:**
  - No rival
  - Chaser (smart) = the same chaser with a near-route lair, patrol, memory, cut-off and anti-loop. Hover the ⓘ for the
    one-line explanation.
  - "Rival details" lets you set each switch, including anti-loop.
- **Twists:** fuel + stations, one-way streets, Heavy Cargo.

**Map Editor (its own view).**
- **To edit:** choose what a click does (add delivery stop / add charging station / remove), then click cells on the grid.
  You can also type a row/col, or press ✕ next to any stop or station in the lists.
- **Validation:** every edit is checked against the whole map (`ui_core.validate_map`) and rejected, with the reason, if the
  cell is:
  - outside the grid, an obstacle, or the start
  - a duplicate, or both a stop and a station
  - not reachable both ways from the start (one-way streets)
  - part of a map that is not fuel-feasible. In that case the message also shows the smallest capacity that works.
- Accepted edits are used at once by every view: the route, the game and the rival analysis.
- **Reset to instance** restores the generated map. **Export as config overrides** downloads an `overrides:` block for
  `config.yaml`.

**Light / dark mode.**
- The toggle switches the whole app: page, sidebar, cards, grid, charts and log colours, all from CSS variables plus the
  matching Plotly colours.
- The first view follows the browser's theme.
- Terrain colours were chosen to stay distinguishable in both themes.

**Layout rules (tested at 1366×768, 1920×1080 and 125% zoom, both themes).**
- The page scrolls normally.
- The grid has a fixed height and never moves during playback (we measured its position on every tick).
- The log has a fixed height with its own scrollbar.

## 5. Changing a parameter live (viva)

All parameters come from `instance.json` (generated) plus `config.yaml` (what you edit). Nothing is hard-coded.

1. Open `config.yaml` and add the change under `overrides:`, for example:
   ```yaml
   overrides:
     slip_probability: 0.5
     fuel_capacity: 160
     delivery_stops: [[17, 18], [4, 4], [6, 2], [3, 7], [10, 10]]
   ```
   - Twists are switched under `twists_enabled:` (`fuel`, `one_way`, `heavy_cargo`).
   - Game and rival rules are under `game:`.
   - The model is under `llm: model:`.
2. Run `python run_all.py --quick`. The results go to `results/quick/`. Or run a single part, such as
   `python src/part_b.py --quick`, which takes about 1 min.
3. Or change it directly in the Streamlit UI. Stops and stations are edited in the Map Editor view, and the edits can be
   exported as an `overrides:` block.

### What can be changed (all tested live)

| Where in `config.yaml` | Keys |
|---|---|
| `overrides:` (instance values) | `slip_probability`, `fuel_capacity`, `delivery_stops` (any number), `start`, `charging_stations`, `one_way_cells` (`[row, col, "N/S/E/W"]`), `terrain_cost`, `adversary_search_depth` |
| `twists_enabled:` | `fuel`, `one_way`, `heavy_cargo` |
| `game:` | `agent_depth`, `window_radius` (keep ≥ `trigger_distance`), `trigger_distance`, `chaser_terrain`, `chaser_sight`, `capture_penalty`, `max_captures`, `turn_limit`, `fuel_reserve`, `reserve_max_extra_cost`, `n_games`, `weights` |
| `game:` rival switches | `rival_type` (`none` / `smart`), `lair_mode` (`near_route` / `random`), `patrol`, `memory_turns`, `anti_loop` (+ `loop_window`, `loop_repeats`, `commit_turns`, `repeat_penalty`), and `rival_upgrade` (the smart-chaser preset). The defaults are the smart chaser. Our instance's rival type is always *chaser*: "smart" is the same chaser with smarter behaviour |
| `llm:` | `model`, `base_url`, `temperature`, `think` |
| `members:` | names and CMS IDs; `run_all.py` regenerates the whole instance from the CMS IDs |

Notes:
- If the change makes delivery impossible (for example `fuel_capacity: 100`), every part stops with a clear message giving the
  minimum capacity that works (117).
- Changing the stops changes the LLM prompt, so Part D needs Ollama to produce new replies. Without Ollama it is skipped with a
  message, and the original Part D results stay.
- `grid_size`, `obstacle_density`, `adversary` and `twists` are descriptive only. The grid itself comes from the CMS IDs.

## 6. Project structure

```
oel_instance.py        instructor's generator (unchanged, only imported)
config.yaml            members, twist flags, overrides, game rules, LLM settings
instance.json          generated instance + derived twist parameters (src/make_instance_json.py)
run_all.py             one-command reproduction
app.py                 OFFICIAL UI (Streamlit + Plotly): streamlit run app.py
.streamlit/config.toml accent colour for Streamlit's own widgets
ui/                    optional HTML version of the UI: server.py (stdlib JSON API) + index.html, style.css, app.js
src/ui_core.py         shared UI back end: params, plans, game traces, rival node counts, LLM runs, map validation
src/config.py          load_params(): instance.json + config.yaml overrides, stamp, CMS-ID seeds
src/world.py           grid, vectorised cost map, one-way rule, Heavy Cargo burn, scenarios, reflex demo
src/search.py          DeliveryProblem + BFS, UCS, DLS, IDS, Greedy, A*, weighted A*, fuel_feasible
src/heuristics.py      our heuristic (nearest + MST + fuel check), baselines, consistency check
src/game.py            reduced game, Minimax, Alpha-Beta, move ordering, evaluation function
src/simulator.py       slip, chaser policy (smart: cut-off, patrol, memory, near-route lair), anti-loop, no-rival mode, capture rule, replanning, UI event log
src/llm_agent.py       LLM dispatcher: tools, validation layer, ChatOllama + reply cache
src/part_b|c|d|e.py    experiments for each part (tables + figures)
src/part_c_smart.py    Part C against the smart chaser (all 5 weights > 0 = project Task 1), parallel + cached
--- semester project ---
src/api.py             plan(start, goals, ...) and cost(a, b, ...): the only way project code plans or measures travel
src/fleet.py           project settings, slot length L, seeded parcel generator (daily + stress test)
src/csp.py             fleet CSP model (a)-(f) + plain backtracking, MRV + forward checking, min-conflicts
src/risk.py            hidden true risk world, CPT learning by counting, pgmpy network + VE, rejection sampling,
                       risk map / risk-aware costs, the 4 road segments
src/control_tower.py   daily simulation: schedule, routing, slip, rival, delays, disruptions, rescheduling, C0/C1/C2
src/llm_agent.py       (also) FleetDispatcher: the 4 project tools with validation, prompt, request loop
src/project_*.py       experiments for Tasks 2-4 (tables + figures in results/project/)
src/ui_tower.py        back end of the Control Tower page in app.py
data/project_requests.json  the 10 dispatcher requests with their correct tool calls
tests/test_project.py  project self-checks
src/costmap_bench.py, plot_grid.py, make_instance_json.py, report.py
data/requests.json     20 dispatcher requests with their correct tool calls
docs/                  twists.md, part_a..d.md, report_notes.md, viva_prep.md
results/               every generated table and figure; grid.png (light) and grid_dark.png = the map drawn in the UI's style
src/ui_theme.py        the UI colour palette, shared by app.py and the figures
PROGRESS.md            work log
```

## 7. Rules followed

- BFS, UCS, DLS, IDS, Greedy, A*, Minimax and Alpha-Beta are written from scratch. No networkx, simpleai or AIMA search code is used;
  networkx is not used at all.
- All randomness is seeded from our CMS IDs (`config.cms_seed`).
