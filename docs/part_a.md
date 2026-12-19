# Part A — World Model and Agent Formalisation

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Instance `fb8c20d6`: 20×20 grid, road=2 grass=4 mud=6 ford=9, obstacle density 0.278,
start (2,18), stops S1 (17,18), S2 (4,4), S3 (6,2), S4 (3,7), S5 (13,13), rival = chaser
(depth 6), slip 0.18. Twists: fuel + 4 charging stations (capacity 140), 5 one-way corridors,
and Heavy Cargo (fuel per move = 1 + parcels on board). Twist details are in `docs/twists.md`.

## A.1 Vectorised cost map and benchmark

`world.build_cost_map()` turns the terrain grid into a cost grid with a single NumPy operation:

```python
lut = np.array([2, 4, 6, 9])                                  # road, grass, mud, ford
cost = np.where(grid >= 0, lut[np.clip(grid, 0, 3)], np.inf)  # obstacles -> inf
```

`lut[...]` is *fancy indexing*: NumPy uses every terrain value as an index into the 4-entry table,
and it does this inside a compiled C loop. The pure-Python version (`build_cost_map_loop`) visits each cell with
`if/else` in the interpreter. Both versions return identical arrays (checked with an `assert`).
**Convention:** moving into a cell costs that cell's terrain cost.

Results (`results/costmap_benchmark.md`, `.png`, from our last full run, best of 7 repeats. Microsecond timings vary between
runs, and the mid-size speed-ups move the most (for example 100×100 gave 30× in one earlier run and 57× in this one):

| Grid | Vectorised (µs) | Loop (µs) | Speed-up |
|---|---|---|---|
| 20×20 (ours) | 8.3 | 63.3 | **7.7×** |
| 40×40 | 10.8 | 262.8 | 24.4× |
| 100×100 | 25.7 | 1457.9 | 56.7× |
| 200×200 | 79.5 | 6000.3 | 75.5× |
| 500×500 | 2191.5 | 43467.3 | 19.8× |

Why the speed-up grows and then falls:
- On a 20×20 grid there are only 400 cells. Most of the 8 µs is the fixed cost of calling NumPy functions,
  not real work, so the speed-up is modest.
- As the grid grows, that fixed cost is spread over more cells, and the speed-up reaches about 75× at 200×200.
- At 500×500 the vectorised version creates four temporary 250,000-element arrays (`clip`, lookup,
  `>=`, `where`). These no longer fit in the CPU cache, so memory traffic, rather than the computation,
  limits the speed.

## A.2 PEAS description

| | Description for our instance |
|---|---|
| **Performance measure** | (1) All 5 parcels delivered: success or failure. (2) Total **terrain path cost** (lower is better). (3) **Never running out of fuel**: hitting 0 fuel away from a station is a failure (Twist 1, made harder by Heavy Cargo). (4) **Not being caught by the chaser** (a capture costs a penalty, defined in Part C). (5) Secondary: fuel left at the end, number of replans after slips, number of steps. |
| **Environment** | The 20×20 grid city with 4 terrain types and blocked cells. 4 charging stations. 17 one-way road cells in 5 corridors. 5 delivery stops. The chaser agent. Movement that slips with probability 0.18. |
| **Actuators** | Move N/S/E/W by one cell. A move against a one-way arrow, into an obstacle or off the grid is not available. Delivering is automatic when the agent enters a stop. Refuelling to full is automatic when it enters a station. |
| **Sensors** | Own position (r,c). Fuel level. Set of delivered stops, which also gives the parcels on board and so the next burn rate. The chaser's position. The known map: terrain, obstacles, one-way arrows, stations, stops. After each move, the cell actually reached, which is how a slip is detected. |

How each twist enters PEAS:
- **Fuel:** a failure condition in P, stations in E, refuelling as an action effect in A, fuel gauge in S.
- **One-way:** E (arrows on the map) and A (some moves are removed).
- **Heavy Cargo:** links the sensors (parcels on board) to the fuel cost of every action, so the
  same move costs 6 fuel at the start and 1 fuel at the end.

## A.3 Environment classification

| Property | Our answer | Justification for our instance |
|---|---|---|
| **Observable** | **Fully observable** | We have no fog twist. The agent knows the whole map, its own cell, its exact fuel, which stops are delivered and where the chaser is. What it cannot observe is the chaser's *future* moves, but that is a matter of strategy, not hidden state. |
| **Deterministic** | **Stochastic (and strategic)** | A chosen move succeeds only with probability 0.82. With 0.18 the agent slips, so the same action in the same state can lead to different cells. The chaser's moves also depend on the agent's moves, which makes the environment *strategic*. Terrain costs, the one-way rule, fuel burn and refuelling are themselves deterministic rules. That is why Part B can plan deterministically and Part C must replan after slips. |
| **Episodic** | **Sequential** | Every move changes the future. Fuel spent now limits where the agent can go later. With Heavy Cargo, the *order* of deliveries changes the burn rate of every later move. Entering a one-way corridor commits the agent to its direction. A greedy choice now (for example skipping a station) can make the episode fail 10 moves later. |
| **Static** | **Dynamic** | The chaser moves every turn, so the world changes even if the agent waits. The *map* itself (terrain, obstacles, arrows, stations) is static. That is why we can precompute shortest-path tables once for the heuristic. Our game is turn-based, so the world doesn't change *while* the agent is thinking. Strictly, the map-only planning problem is static and the full problem is dynamic. |
| **Discrete** | **Discrete** | Finite cells (273 free), 4 actions, whole-number fuel (0–140), finite delivered-sets (2⁵ = 32), turn-based time. |
| **Single / multi-agent** | **Multi-agent, competitive** | The chaser is a second agent whose goal (catch us) is opposed to ours. We model it as zero-sum in Part C, which is why we use Minimax / Alpha-Beta. Part B ignores the chaser and is a single-agent problem. |
| (Known) | Known | All rules (costs, slip probability, burn formula, one-way rule) are given to the agent, so it can plan with a model instead of having to learn one. |

## A.4 Agent type

**Utility-based agent, built on a goal-based planner.**
- *Goal-based part (Part B):* the goal test is "all 5 stops delivered, fuel never negative". A* searches
  over states (position, delivered set, fuel) for the cheapest plan that reaches the goal. A plan is needed because
  the right action depends on where we want to end up, not only on the current percept.
- *Why utility-based overall:* reaching the goal is not enough. The agent has to trade off several things that
  a yes/no goal cannot express:
  - path cost against **fuel margin**: a slightly longer route past a station is safer under slip 0.18
  - delivery order: under Heavy Cargo, a cheap-cost order can be fuel-infeasible
  - **risk of capture**: the chaser at depth 6
  
  A utility function (the Part C evaluation function: distance from chaser, distance to next stop,
  fuel margin, parcels on board, …) scores these trade-offs. Because moves are stochastic, the agent should prefer
  actions with good *expected* outcomes, which is again a utility idea.

**Why a simple reflex agent fails (shown on our instance).** A simple reflex agent maps the current percept
to an action with condition-action rules and has no model or plan. We simulated the obvious rule,
"step toward the nearest undelivered stop". To reproduce, run `python src/world.py`:

- It delivers S1 (17,18) after 15 moves with 50 fuel left (it burned 6 per move while carrying 5 parcels).
- It then heads for S5 (13,13) and **runs out of fuel at (15,14) after 25 moves**. A station at (14,12) was
  only 3 moves away, but nothing in the rule says "refuel now because the next leg needs more fuel than you have".

General reasons it fails here:
1. **Fuel needs lookahead.** Whether to detour to a station depends on how far the *next* stops are and
   how many parcels remain (Heavy Cargo). A single percept does not contain this.
2. **Delivery order matters** under Heavy Cargo. This is a sequencing decision, so it needs search over orders.
3. **One-way streets** can make "move closer" a trap. The straight-line-closer cell may be one the agent
   cannot leave in the needed direction.
4. **Memory:** "which stops are done" is not visible in the current cell. It must be remembered (internal state).
5. **Slip and chaser:** after a slip, the old plan is stale, and the chaser's response depends on our move. Both need
   a model of the world (model-based) and lookahead (Minimax). A reflex rule has neither.
