# Part C — The Rival Agent (Chaser)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Our only rival is the **smart chaser** (C.7). To regenerate:
- `python src/part_c_smart.py` → node counts, weight tuning, 30 games per agent and the slip sweep in `results/smart_chaser/`
- `python src/part_c.py` → no rival vs smart chaser (`results/c_rival_upgrade.md`) and the robot alone (`results/c_no_rival.md`)

Add `--quick` for fewer games. Every parameter below is in `config.yaml → game:`.

## C.1 Rules of the game we designed

| Rule | Value | Why |
|---|---|---|
| Rival | **Chaser** (smart behaviour, C.7), search depth **6 plies** (from the instance) | the instance gives the rival type and depth |
| Chaser movement | 1 cell per turn, respects one-way streets, **road and grass only** (a "road vehicle") | our first, unrestricted chaser won almost every game, which left nothing to evaluate. Terrain gives us a real trade-off: escaping through mud or ford costs 6–9 per step instead of 2–4 |
| Chaser sight | pursues only if it can reach us within **7 moves**; otherwise it drives back to its lair | a rival that tracks us across the whole map forever is unrealistic, and it makes every game a pure chase |
| Chaser lair | seeded, on the road/grass island closest to our A* route, ≥ 8 moves from our start | so the chaser takes part in the game but does not catch us on turn 1 |
| Turn order | our agent moves (and may slip), then the chaser moves | a sequential game, as Minimax needs |
| **Capture** | the chaser enters our cell → **+30 cost**, and the chaser is sent back to its lair. The **3rd capture = loss** | a capture is costly but not instantly fatal, so the agent has to weigh evasion against progress |
| Slip | with p = 0.18, our move goes to one of the 2 **perpendicular** legal cells (or stays put if neither exists). Fuel is burned anyway | the AIMA-style "skid sideways" model. The chaser does not slip |
| Win | all 5 parcels delivered, never caught | |
| Draw | all 5 delivered, but caught 1–2 times | the job was done, at a price |
| Loss | caught 3 times, out of fuel / stranded (no fuel-feasible plan left), or 250-turn limit | |

## C.2 The reduced game

The full game state is (our cell, chaser cell, deliveries, fuel), about 273 × 273 × 32 × 141 ≈ **336 million** states.
That is far too many for Minimax. We reduce it in three ways:

1. **Only when it matters.** Game search runs only when the chaser can reach us within **5 moves** (trigger distance).
   Otherwise the agent simply follows its A* plan.
2. **Local window.** Both players may only move inside an **11×11 window** centred on our agent at the root (radius 5,
   which is ≥ the trigger distance, so the chaser always starts inside it).
3. **Depth limit.** 6 plies (3 moves each). Leaves are scored by our evaluation function. Terminal states:
   - capture = −1000 − (depth left), so sooner is worse
   - all delivered = +1000 + (depth left)
   - fuel dead end (the Part B `fuel_dead` check) = −1000 − (depth left)

The agent's moves inside the game are exactly the Part B successors, so one-way streets, fuel, Heavy Cargo, refuelling and
delivering all apply inside the game tree.

**The chaser's own search.** The chaser runs the same `alphabeta` code with *its own* utility: maximise closeness and catch us,
assuming we only flee. It is deliberately **not** the negation of our evaluation function. If it were, the rival's behaviour would
change every time we tuned our weights, and tuning would chase a moving target.

## C.3 Minimax and Alpha-Beta (from scratch, `src/game.py`)

- `minimax()` visits every node down to the depth limit.
- `alphabeta()` keeps α (the best value MAX can already guarantee) and β (the best value MIN can guarantee). It stops looping over
  a node's children as soon as α ≥ β, because the opponent would never allow that line.
- **Our move ordering** (`order_children`):
  - our agent: moves that deliver or refuel first, then the moves that put the **most distance** between us and the chaser, then
    the moves closest to the next stop
  - the chaser: moves that get **closest** to us first
  - Alpha-Beta prunes most when the best move is tried first, and in a pursuit game "flee" and "approach" are usually the best moves.
- A test (`tests/test_core.py`) and the experiment both check that Alpha-Beta returns **exactly** Minimax's value and move.

**Node counts** (`results/smart_chaser/c_node_counts.md`, `.png`): mean per decision over 40 real game-mode positions taken
from seeded games against the smart chaser.

| Depth (plies) | Minimax | Alpha-Beta, no ordering | Saved | Alpha-Beta, our ordering | Saved | Same value & move |
|---|---|---|---|---|---|---|
| 2 | 11 | 9 | 16.3% | 9 | 17.0% | 40/40 |
| 3 | 30 | 22 | 26.5% | 19 | 34.8% | 40/40 |
| 4 | 69 | 40 | 41.8% | 33 | 52.5% | 40/40 |
| 5 | 190 | 78 | 58.7% | 60 | 68.4% | 40/40 |
| 6 | 454 | 136 | 70.0% | 96 | **78.9%** | 40/40 |

What this shows:
- Pruning saves more as depth grows: a cut-off near the root removes a whole subtree, and deeper trees have bigger subtrees.
- Our ordering adds about 1–11 percentage points on top of plain Alpha-Beta.
- **Why ordering saves only a little at shallow depth:** the branching factor is small (2–4 legal moves; walls and one-way streets
  remove the rest). Even unordered Alpha-Beta often tries a good move early, so there is little left for ordering to gain.
  At depth 2 there is almost nothing to prune at all.
- Our "flee first" rule is also not always right. When the chaser is far inside the window, the best move is often "go towards the
  stop", so the ordering sometimes tries the wrong move first.
- Time per decision at depth 6: Minimax 3.1 ms, Alpha-Beta 0.9 ms (about 3.5× faster; absolute times vary with the laptop's load).

## C.4 Our evaluation function

`E(s) = w_chase·chase + w_progress·progress − w_cargo·5·onboard + w_fuel·slack + w_escape·escape`

| Feature | Definition | Why it is there |
|---|---|---|
| chase | moves the chaser needs to reach us (capped at 10). If we stand on mud or ford, it is the moves to the cell next to us + 1 | safety. True path distance (one-way and terrain aware), not Manhattan, so walls and one-way streets count |
| progress | −(our Part B heuristic) / 10 = minus the lower bound on the remaining delivery cost | keeps the agent working towards the next stops while it evades. Without it, the agent would just run away |
| onboard | parcels still on board | rewards deliveries. It is needed because "progress" can *rise* right after a delivery (the nearest-stop term jumps to the next stop), which would otherwise make the agent avoid delivering. It also captures Heavy Cargo: each parcel on board raises the fuel burn |
| slack | (fuel − burn × moves to the nearest station) / burn, clipped to [−10, 10] | how many spare moves we have before we *must* refuel. Heavy-Cargo aware through burn. This stops the agent from fleeing until it is stranded |
| escape | number of legal moves from our cell | dead ends and one-way corridors are traps in a pursuit game, so more exits means safer |

These features are not textbook: they combine our fuel, Heavy Cargo and one-way twists with the pursuit structure.

### Weight tuning (`results/smart_chaser/c_weight_tuning.md`)

The brief asks for "at least four features" in use, so **every weight must be strictly positive**.

**Grid:** chase ∈ {0.25, 0.5, 1} × fuel ∈ {0.25, 0.5, 1} × escape ∈ {0.5, 1, 2} × cargo ∈ {1, 2}, progress = 1:
54 settings.

**Games:** 12 tuning games per setting, on seeds `tune-i`, which are different from the evaluation seeds, so we don't overfit.
Tuning uses a *relentless* smart chaser (sight 99) so that every game contains encounters.

**Score:** wins + ½·draws, then fewer captures, then lower mean cost.

**Result:** chase 0.25, progress 1, cargo 1, fuel 1, escape 0.5 (`c_tuned_weights.json`). It scored 2.0 on the tuning games
(1 win, 2 draws, 9 captures). Evidence that zero weights were also tried: the grid that allowed zeros is kept as
`c_weight_tuning_with_zero.md` (its best setting scored 1.5), and `c_old_vs_new.md` compares the two weight sets.

**What each feature costs or gains.**
- **chase (0.25):** keeps a little distance from the chaser even before the ±1000 terminal values see a capture. It costs some
  detours, which is why its best weight is the smallest one in the grid.
- **fuel (1):** fuel slack before the next station. Under Heavy Cargo a detour can burn 6 fuel per move, so this feature stops
  evasive moves that leave us unable to reach a station. It is the main reason slip-0 games are won 30/30.
- **escape (0.5):** the number of legal moves; it keeps us out of dead ends and one-way corridors where the chaser can trap us.
  Too large (1–2) and the agent prefers open crossings over progress.
- **progress (1) and cargo (1):** the remaining-cost lower bound and the parcels on board keep the agent delivering. Cargo 1 and
  cargo 2 tied on the tuning games; the first of the tied settings in grid order was kept.

## C.5 Results: games against the smart chaser

30 evaluation games per agent (seeds `game-i`, slip 0.18, sight-7 smart chaser), with Wilson 95% intervals
(`results/smart_chaser/c_games.md`):

| Agent | Win | Draw | Loss | Captures/game | Cost (finished) | Game-mode turns/game | Loss reasons |
|---|---|---|---|---|---|---|---|
| **Alpha-Beta, tuned** | 0/30 = 0% [0, 11] | 3/30 = 10% [3, 26] | 27/30 = 90% [74, 97] | 1.10 ± 0.40 | 681.0 ± 520.7 | 13.7 ± 4.2 | stranded 22, caught ×3: 5 |
| Alpha-Beta, hand-picked | 0/30 = 0% [0, 11] | 1/30 = 3% [1, 17] | 29/30 = 97% [83, 99] | 1.57 ± 0.45 | – | 15.5 ± 4.6 | stranded 20, caught ×3: 9 |
| Alpha-Beta, tuned, **no fuel reserve** | 2/30 = 7% [2, 21] | 2/30 = 7% [2, 21] | 26/30 = 87% [70, 95] | 1.00 ± 0.42 | 590.5 ± 264.2 | 13.3 ± 3.5 | stranded 21, caught ×3: 5 |
| Plan-only (ignores chaser) | 0/30 = 0% [0, 11] | 0/30 = 0% [0, 11] | 30/30 = 100% [89, 100] | 1.77 ± 0.47 | – | 0.0 | stranded 16, caught ×3: 14 |

What this shows:
- **Game search matters against the smart chaser.** Plan-only is caught three times in 14 of 30 games and never finishes.
  Tuned Alpha-Beta cuts "caught 3 times" to 5 and captures per game from 1.77 to 1.10, and finishes 3 games (draws).
- **Tuning helps:** the hand-picked weights are caught 3 times in 9 games and finish only 1.
- **Fuel, not the chaser, still decides most games:** 22 of the tuned agent's 27 losses are strandings. Evading burns fuel, and
  under Heavy Cargo every slip wastes up to 12.
- The fuel reserve does not help here (2 wins without it, 0 with it); the intervals overlap, so this is noise at 30 games.
- **Without slip** the same agent wins **30/30** (table below), which confirms that slip + Heavy Cargo, not the rival, is the main
  difficulty of our instance.

## C.6 Slip, replanning, and what the deterministic assumption gets wrong

A*, Minimax and Alpha-Beta all assume that every move succeeds. The simulator does not. **After every slip the agent replans with
A*** from its real state (position, deliveries, fuel), and in game mode Alpha-Beta is re-run every turn anyway.

`results/smart_chaser/c_slip_replanning.md`: 30 games per slip value, tuned agent. Extra cost and fuel are measured against the
deterministic optimum (cost 268) and exclude capture penalties.

| Slip p | Win [95% CI] | Slips/game | Slip replans/game | Other replans/game | Extra cost (finished) | Extra fuel (finished) | Fuel failures | Captures within 2 turns of a slip |
|---|---|---|---|---|---|---|---|---|
| 0.00 | **30/30 = 100%** [89, 100] | 0 | 0 | 14.9 ± 0.8 | 282.9 ± 16.5 | 290.0 ± 21.6 | 0 | 0/0 |
| **0.18** | 0/30 = 0% [0, 11] | 13.5 ± 2.8 | 13.5 ± 2.8 | 7.0 ± 2.3 | 353.0 (3 draws) | 370.7 | 22 | **32/33** |
| 0.30 | 0/30 = 0% [0, 11] | 14.5 ± 5.0 | 14.5 ± 5.0 | 2.8 ± 1.4 | – | – | 27 | 20/22 |
| 0.50 | 0/30 = 0% [0, 11] | 8.9 ± 2.2 | 8.9 ± 2.2 | 0.3 ± 0.4 | – | – | 28 | 7/7 |

"Other replans" are A* replans that were not caused by a slip, mostly after an evasive game-search move made the plan stale.

- **Replanning after slips happens about 13–14 times per game at p = 0.18**: once after every slip.
- At slip 0 every game is won, but the agent still replans about 15 times to evade the chaser, and those detours are the extra
  cost and fuel over the deterministic plan.
- **32 of 33 captures at p = 0.18 happened within 2 turns of a slip.** The chaser catches us when our move did *not* go where
  Minimax assumed.
- **What breaks at p = 0.5:** no game is finished; 28 of 30 strand. Half of all moves fail, and each failure costs up to 12 fuel
  under full cargo. Slips per game drop at 0.5 only because games end earlier.

**What the deterministic assumption gets wrong (our findings):**
1. **Deterministic optimal plans have no fuel slack.** The cost-optimal plan runs the tank down to 15, and with a larger tank it
   just switches to a cheaper delivery order and still runs it down (capacity 159 → min fuel 9, 170 → 7, 180 → 17).
   *The planner spends every spare unit of fuel to save cost*, so the first few slips (each wasting about 2 moves × 6 fuel under full
   cargo) make the plan infeasible. A bigger tank alone does not create slack in the *plan*; an explicit preference for spare fuel does (our fuel-reserve rule).
   With that rule a bigger tank does help: without a rival, 33% wins at capacity 140 against 60–63% at 170–200 (C.7).
2. **Heavy Cargo makes early slips the most expensive.** A slip in the first leg (5 parcels on board) wastes 12 fuel, but only 2 fuel
   after the last delivery. So most strandings happen before the 3rd delivery.
3. **Minimax assumes our evasive move lands where we chose.** With a slip we may skid towards the chaser instead. A probabilistic
   model (Expectiminimax: chance nodes with 0.82 / 0.09 / 0.09) would value risky moves next to the chaser more honestly.
4. **Replanning thrash.** Replanning with a hard fuel reserve after every slip sent the agent back to the station it had just left
   (finished games cost about 600 instead of about 270). We fixed it by accepting a reserve plan only if it costs ≤ 24 more than
   the optimal plan.


## C.7 The smart chaser

Our instance's rival type is **chaser**. The smart chaser is that chaser with smarter behaviour, not a different rival type
(the generator's separate "interceptor" adversary is not used). Each behaviour is a `config.yaml -> game:` switch, and all are
on by default (the UI, Part C and the control tower all use the smart chaser).

### Why a plain chaser was not enough
- The chaser is a road vehicle (road and grass only). On our map those cells form **41 separate islands** that it can drive in
  both directions, the largest only 26 cells.
- With a random lair it was often stranded on a tiny island far from our route and never moved in most games, so there was
  nobody to play against and plan-only scored the same as Alpha-Beta.
- Out of sight it simply waited at its lair.
- **Livelock:** depth-limited Alpha-Beta has no memory. "Step back, step forward" could look best every turn, and the chaser
  mirrored it; positions alternated for up to 15 turns and a game ended at the turn limit.

### What the smart chaser adds (`game.rival_upgrade`)
| Switch | Plain chaser | Smart (our setting) | What it does |
|---|---|---|---|
| `lair_mode` | `random` | `near_route` | lair on the road/grass island that gets closest to our A* route (ties: larger island), still seeded and ≥ 8 moves from the start |
| `patrol` | `false` | `true` | out of sight it cycles between its island cells closest to each stop and charging station, instead of parking |
| `memory_turns` | `0` | `8` | after losing sight it heads for our last seen position for 8 turns |
| `rival_type` | `chaser` | `smart` | **cut-off:** it predicts our cost-optimal A* plan (it knows the stops) and drives to the earliest cell on it that it reaches no later than we do |
| `anti_loop` | `false` | `true` | see below |

Kept unchanged: road vehicle, sight 7, and its own depth-6 Alpha-Beta once within 5 moves.

**Anti-loop:**
- **Our agent:**
  - **Repetition penalty:** a search leaf that recreates one of the last 12 (agent, chaser, delivered) states loses 15
    evaluation points, and such moves are searched last.
  - **Loop breaking:** a near-chaser state seen 3 times in a game triggers a 4-turn detour, an A* route on which the chaser's cell
    and its neighbours are expensive. Repeats are counted over the whole game, which also catches a slower loop of about
    20 turns: refuel → approach a stop next to the lair → flee.
- **The chaser:** it holds position instead of mirroring us back to the position pair of 2 turns ago.
- The log shows these as "REASON loop detected …, committing to detour" and "RIVAL loop detected: holding position".

### Results (`python src/part_c.py` → `results/c_rival_upgrade.md`)
30 games per row, seeds `game-i`, slip 0.18, tuned weights, Wilson 95% intervals.

| Rival | Agent | Win | Draw | Loss | Captures/game | Game-mode turns/game | Loss reasons | Back-and-forth (mean, max) | Turn-limit losses | Rival never moved |
|---|---|---|---|---|---|---|---|---|---|---|
| No rival | Alpha-Beta | 10/30 = 33% [19, 51] | 0 | 20/30 = 67% [49, 81] | 0.00 | 0.0 | stranded 20 | 2.8 (7) | 0 | – |
| No rival | plan-only | 10/30 = 33% [19, 51] | 0 | 20/30 = 67% [49, 81] | 0.00 | 0.0 | stranded 20 | 2.8 (7) | 0 | – |
| **Smart chaser** | **Alpha-Beta** | 0/30 = 0% [0, 11] | **3/30 = 10% [3, 26]** | 27/30 = 90% [74, 97] | **1.10 ± 0.40** | 15.0 ± 4.6 | stranded 22, caught ×3: 5 | 0.7 (3) | 0 | 0/30 |
| **Smart chaser** | **plan-only** | 0/30 = 0% [0, 11] | 0 | 30/30 = 100% [89, 100] | **1.77 ± 0.47** | 5.2 ± 1.3 | caught ×3: 14, stranded 16 | 0.0 (0) | 0 | 0/30 |

What this shows:
- **The smart chaser takes part in every game:** it moved in 30/30 games.
- **Game search matters.** Plan-only is caught three times in 14 of 30 games and never finishes. Alpha-Beta cuts "caught 3
  times" from 14 to 5 and still finishes 3 games.
- **The smart chaser costs fuel.** Evading and detouring burn fuel, so Alpha-Beta's strandings rise from 20 (no rival) to 22.
- **No livelock.** No turn-limit losses, and the longest back-and-forth run is 3 turns. Runs of up to 7 also happen with no rival
  at all, from slips (skid sideways, then step back), so they are not a livelock. A test checks UI seeds 0–9: at most 4
  back-and-forth turns and no turn-limit loss.

### The robot without a rival (`python src/part_c.py` → `results/c_no_rival.md`)
`rival_type: none`: no chaser, no game search, no captures. 30 games per row (seeds `game-i`):

| Slip p | Capacity 140 | Capacity 170 | Capacity 200 |
|---|---|---|---|
| 0.00 | **30/30 = 100%** [89, 100] | 30/30 = 100% | 30/30 = 100% |
| 0.18 | **10/30 = 33%** [19, 51] | 18/30 = 60% [42, 75] | 19/30 = 63% [46, 78] |
| 0.30 | 2/30 = 7% [2, 21] | 6/30 = 20% [10, 37] | 2/30 = 7% [2, 21] |

Every loss is a **stranding** (no fuel-feasible plan left). Parcels delivered per game at slip 0.18: 2.7 (capacity 140),
3.4 (170), 3.8 (200).

**Why the robot fails without a rival: slip + Heavy Cargo strand it; the search is not the problem.**
- With slip 0 it wins every game. The A* plan is optimal and feasible, and costs only +6 over the deterministic plan (the
  fuel-reserve rule).
- Each slip costs about 2 extra moves, and under Heavy Cargo each move burns up to 6 fuel (5 parcels on board). At slip 0.18
  that is about 11 slips per game, mostly in the first legs, where the burn is highest.
- A bigger tank helps at slip 0.18 (33% → 60–63%) because it buys slack for those wasted moves.
- At slip 0.30 even 200 fuel is not enough (7%): about 15–17 slips per game waste more fuel than any tank holds between stations.
- At slip 0.5 (C.6) no game is finished.
- So with no rival at all, about two thirds of the games at our settings are lost to uncertainty. That is the baseline the
  chaser rows above must be read against.

## C.8 Project Task 1: all 5 evaluation features in use

The project brief asks for at least four evaluation features in use. The C.4 tuning keeps every weight > 0 (chase 0.25,
progress 1, cargo 1, fuel 1, escape 0.5). Against weights tuned with zeros allowed (chase 0, fuel 0, escape 1, cargo 2), on the
same 30 evaluation games (`results/smart_chaser/c_old_vs_new.md`):

| | Zeros allowed | All 5 > 0 (ours) |
|---|---|---|
| Win | 1/30 = 3% [1, 17] | 0/30 = 0% [0, 11] |
| Draw | 3/30 = 10% [3, 26] | 3/30 = 10% [3, 26] |
| Loss | 26/30 = 87% [70, 95] | 27/30 = 90% [74, 97] |
| Captures/game | 0.70 ± 0.36 | 1.10 ± 0.40 |
| Replans/game (slip + evade) | 19.4 ± 5.8 (13.2 + 6.2) | 20.5 ± 4.7 (13.5 + 7.0) |
| Wins at slip 0 | 22/30 = 73% | **30/30 = 100%** |

**Honest reading.** At slip 0.18 the two weight sets are within each other's 95% CIs, and most losses are strandings (22 of 27),
which no weight can fix (see the no-rival table). With every feature active the evaluation function is complete, as the brief
asks, and the agent is clearly better when moves are reliable (slip 0: 30/30 wins).
