# Part D — LLM Dispatcher

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

To regenerate:
- `python src/part_d.py` calls Ollama for any reply that is not cached yet.
- `python src/part_d.py --skip-llm` uses only the cached replies in `data/llm_cache.json`, takes seconds, and needs no Ollama.

Outputs: `results/d_comparison.md`, `d_requests.md`, `d_errors.md`, `d_traces.md`, and `data/llm_runs.json`.

## D.1 Set-up

| Item | Choice | Why |
|---|---|---|
| Model | **qwen3:4b-instruct** (the non-thinking Qwen3-4B), local, via Ollama (`config.yaml → llm.model`) | no API key, free, reproducible. See the deviation note below |
| Wrapper | `langchain-ollama` `ChatOllama(...).bind_tools(...)`, **temperature 0**, `num_ctx` 2048, `num_predict` 512 | native tool calling. Temperature 0 makes the replies repeatable |
| Thinking | `llm.think: false`. For a thinking model (`think: true`), the `<think>` block would be saved as the Thought | |
| Hardware | CPU only (i5-1135G7, 7.7 GB RAM), about 3.5–5 tokens/s | this shaped the design below |

**Deviation from the plan: qwen3:4b → qwen3:4b-instruct.**
- We first used the thinking `qwen3:4b`. It thinks before *every* answer, even with thinking switched off (it then writes the
  reasoning as plain text).
- On our CPU, one reply took **6–14 minutes**: request 1 had produced no reply after 14 minutes. Capped at 400–700 tokens, it
  produced no tool call at all.
- 20 requests would have taken several hours, so we switched to the **non-thinking instruct build of the same model**.
  A reply now takes 9–94 s (about 25 s on average), and all 20 requests ran in about 15 minutes.
- The thinking model was then removed from the laptop. Because of this, the traces use a one-sentence "plan" that the model writes
  before its tool calls as the Thought (D.7).
- We also shortened the system prompt to the minimum: stops, terrain names, and "reply only with tool calls, all in one reply".
| Ollama down | clear message: *"Cannot reach Ollama … start Ollama first (run 'ollama serve' …)"* | |

**Keeping the number of LLM calls low.** On this CPU, every reply costs minutes, so:
1. The model must make **all the tool calls it needs in one reply** (system prompt). The dispatcher's answer is built from the
   tool results, with no extra "summarise" call.
2. **Both modes (with and without validation) share the same first reply.** At temperature 0 the reply would be identical anyway.
   A second reply is requested only when validation rejected a call (one retry).
3. **Every reply is cached** on disk, keyed by the hash of model + messages. Reruns are instant and the results stay reproducible.

## D.2 Tools

| Tool | Arguments | What it does |
|---|---|---|
| `plan_route` | `stop_order` (stops that must come first, in order), `avoid_terrain`, `min_final_fuel`, `max_cost`, `algorithm` (astar, ucs, bfs, greedy) | runs our **Part B planners** on the same state space (position, delivered, fuel) with these constraints. It first runs the fast `fuel_feasible` check, so an impossible request answers "infeasible" in milliseconds |
| `check_fuel_feasibility` (**our twist tool**) | `stop_order` or an explicit `route`, plus `min_final_fuel` | can this order or route be driven without running dry, given **Heavy Cargo** burn (1 + parcels on board), capacity 140 and the 4 charging stations? Returns the verdict, final fuel, minimum fuel and number of station visits |
| `simulate` | `steps`, `seed` | drives the last planned route with **slip p = 0.18** and replans after every slip (same constraints). Seeded from our CMS IDs |

How the constraints reach the planner (`search.DeliveryProblem`):
- **Order:** a stop may only be delivered when all stops before it in `stop_order` are done. Entering it earlier just passes through.
- **Minimum final fuel:** the goal test also requires fuel ≥ `min_final_fuel`.
- **Avoid terrain is *soft*:** each avoided cell adds a penalty of 100 to the search cost (not to the reported cost). On our
  instance **every terrain type is unavoidable for some stop**, so a hard ban would make every "avoid" request impossible. With the
  penalty, A* uses as few avoided cells as possible. The start and the stops never count as avoided.
- **One-way streets** are always respected, because they are part of the transition model.

All of these only remove plans or raise step costs, so our Part B heuristic stays admissible.

What our instance makes impossible (this is why some truths are "infeasible"):
- **Only stop 5 (13,13) can be delivered first.** Any other first stop needs a tank of 144–162, and we have 140.
- **No full ban on any terrain is possible.**
- The cost can't go below 268 (the optimum).

## D.3 The 20 requests (`data/requests.json`)

| Group | Requests |
|---|---|
| 5 easy | cheapest route, choose UCS or BFS, "deliver stop 5 first", "avoid ford" |
| 6 medium | avoid mud, ≥ 10 fuel at the end, "deliver (4,4) first" (**infeasible**), two-stop order, a one-way phrase plus an order, a fuel check of a full order (**infeasible**) |
| 6 hard | avoid + fuel, plan + simulate, "cost under 250" (**infeasible**), "deliver to (5,5)" (**not a stop**), two avoids + order, ≥ 120 fuel |
| 3 very hard | full order + fuel, check-then-plan, five constraints + simulate |

Every request comes with the **correct tool calls** (the "oracle"). Executing them is the **direct planner** baseline, and their
results are the truth the judge compares against. Stop numbers ("stop 3") refer to the numbered list in the system prompt.

## D.4 Validation layer (`Dispatcher.check_args`)

Before execution, every LLM argument is checked against the instance:
- known tool and argument names
- every cell is a `[row, col]` pair of integers, inside the 20×20 grid, and not an obstacle
- every `stop_order` entry is a **real delivery stop**, with no duplicates
- terrain names are in {road, grass, mud, ford}, and the algorithm name is known
- `min_final_fuel` is between 0 and 140, `max_cost` > 0, and `steps` is between 1 and 250
- an explicit `route` must start at the depot, use adjacent cells, and **never go against a one-way arrow**
- **fuel feasibility** is checked before any planner runs: `fuel_feasible` inside `plan_route` and `check_fuel_feasibility`

**Without validation**, the dispatcher behaves like a naive tool wrapper: it silently drops what it cannot use (unknown stops,
unknown terrains, bad numbers) and runs the rest. This is exactly how a constraint gets ignored without anyone noticing.
**With validation**, the call is rejected with an explanation (for example *"[5, 5] is not a delivery stop; stops are …"*), and the
LLM gets one retry.

## D.5 Results: LLM vs direct planner (`results/d_comparison.md`, `d_requests.md`)

| Agent | Success [95% Wilson CI] | Mean cost (successful plans) | Tool calls / request | LLM calls / request | LLM s / request |
|---|---|---|---|---|---|
| Direct planner (hand-written calls) | **20/20 = 100%** [84, 100] | 284.8 | 1.10 | 0 | 0 |
| LLM, no validation | **10/20 = 50%** [30, 70] | 295.7 | 1.20 | 1.00 | 23 |
| LLM + validation layer | **11/20 = 55%** [34, 74] | 296.9 | 1.50 | 1.30 | 31 |

Per level, LLM + validation succeeds on: easy 3/5, medium 4/6, hard 3/6, very hard 1/3.

**Cost:**
- Where the LLM succeeded, its plans cost more than the truth in 3 requests: requests 4, 9 and 18 cost 307–311 instead of 268.
  The model added **"avoid mud"**, which nobody asked for, and each of those plans was still judged a success because every
  *requested* constraint held.
- The direct planner is always cheapest, because it encodes exactly the request.

## D.6 Error analysis (`results/d_errors.md`: every error is logged)

| Error type | Requests (no validation) | What happened |
|---|---|---|
| **Invented arguments / hallucinated constraints** | 15 | (a) **stop numbers instead of cells** (`[5]`, `[1]` …) in requests 4, 9, 18, 19, 20. (b) **constraints never requested**: request 1 "cheapest route" became `max_cost: 100` + UCS; requests 5, 7, 12, 13, 17 copied the numbered stop list from the prompt as a **required order 1→2→3→4→5** (fuel-infeasible: only stop 5 can come first), and usually added `avoid_terrain: ["mud"]`. (c) `check_fuel_feasibility` called with a "route" that jumps between non-adjacent cells (19, 20) |
| **Ignored constraint** | 4 | request 10: "deliver (13,13) then (6,2) first", but the plan delivers (17,18) second. Request 15: planned anyway with a non-existent stop. Requests 19/20: required order not respected |
| **Wrong tool** | 1 | request 20: called `check_fuel_feasibility` although not asked. No request was answered with a completely wrong tool |

Why a small model fails like this:
- It **fills every optional argument** of the schema (max_cost 100, min_final_fuel 50, avoid mud) instead of leaving it out.
- It **copies context** (the stop list) into arguments.
- It **mixes up stop numbers and coordinates**.

These are "plausible-looking" arguments, which is what makes them dangerous.

## D.7 Validation layer: before vs after

| | No validation | With validation |
|---|---|---|
| Success | 10/20 | **11/20** |
| LLM calls / request | 1.00 | 1.30 (retries after a rejection) |
| Requests where a bad argument ran silently | 6 | **0** |

- **Fixed by validation: request 15** "Deliver to (5,5) first". Without validation, `[5,5]` was silently dropped and a normal plan was
  returned, as if the user's request had been honoured. With validation it is rejected (*"[5, 5] is not a delivery stop; stops
  are …"*), and no plan is presented.
- **Right only by luck without validation:** requests 4, 9 and 18. The model wrote stop *numbers*. The naive mode dropped them
  silently and planned without any order, and the default optimal plan *happens* to start with stop 5. With validation, the model was
  told why the call was rejected and retried with proper `[row, col]` cells. The outcome was the same, but for the right reason.
- **Not fixed:** requests 19 and 20. The retry repeated the same mistake (stop numbers, non-adjacent "route"), so validation turned
  a wrong plan into an honest rejection rather than a correct plan.
- **What validation cannot catch:** hallucinated constraints that are well-formed (`max_cost: 100`, an unrequested order, "avoid mud").
  Only the request text tells us they are wrong. Fixes we would try next:
  - tool descriptions saying "omit an argument unless the user asked for it"
  - a schema without optional numeric defaults
  - a check that every constraint in the call is mentioned in the request

## D.8 Thought / Action / Observation traces (`results/d_traces.md`)

Two runs (requests 13 and 15) were made with an extra line in the system prompt asking for one sentence of reasoning before the tool
calls. Mapped to **Sense–Reason–Act** (Lab 3):

| Step | Run A: request 13, no validation | Run B: request 15, with validation |
|---|---|---|
| **Sense** | "Plan the route and then simulate 15 steps of driving." | "Deliver to (5,5) first." |
| **Reason (Thought)** | "I will first plan a route for all stops, considering the terrain and fuel constraints, and then simulate 15 steps…" | "The request to deliver to (5,5) first is invalid as (5,5) is not one of the defined stops. I will instead plan a route based on the valid stops…" |
| **Act** | `plan_route(avoid_terrain=["mud"], min_final_fuel=50, max_cost=100)` | `plan_route(max_cost=100)` |
| **Sense (observation)** | `infeasible: the cheapest route meeting the constraints costs 307 > 100` | `infeasible: … costs 268 > 100` |

- Run A shows the typical failure: the Thought is sensible, but the Act adds three invented constraints. The observation is
  "infeasible", so the agent never reaches `simulate`. The plan in the Thought and the actions taken disagree.
- Run B shows the model *reasoning correctly* about the invalid stop, and then still inventing `max_cost=100`.
- The world model (our planner) reports honestly in both cases. The weak link is the step from Reason to Act.
