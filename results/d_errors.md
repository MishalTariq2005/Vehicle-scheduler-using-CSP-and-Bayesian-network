# Part D: every LLM error (log)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| # | Mode | Error type | Detail |
|---|---|---|---|
| 1 | llm | invented_args | plan_route: added constraints the user never asked for: {'max_cost': 100, 'algorithm': 'ucs'} |
| 1 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 1 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'max_cost': 100, 'algorithm': 'ucs'} |
| 1 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 4 | llm | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 4 | llm | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 4 | llm | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 4 | llm | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 4 | llm | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 4 | llm | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 4 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 4 | llm+val | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 4 | llm+val | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 4 | llm+val | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 4 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 4 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 5 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]]} |
| 5 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 5 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]]} |
| 5 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 7 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 7 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 7 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 7 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 8 | llm | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 8 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 9 | llm | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 9 | llm | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 9 | llm | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 9 | llm | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 9 | llm | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 9 | llm | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 9 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 9 | llm+val | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 9 | llm+val | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 9 | llm+val | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 9 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 9 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 10 | llm | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 10 | llm | ignored_constraint | delivery order [[13, 13], [17, 18], [6, 2], [4, 4], [3, 7]] breaks required [[13, 13], [6, 2]] |
| 10 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 10 | llm+val | ignored_constraint | delivery order [[13, 13], [17, 18], [6, 2], [4, 4], [3, 7]] breaks required [[13, 13], [6, 2]] |
| 12 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]]} |
| 12 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 12 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]]} |
| 12 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 13 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 13 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 13 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 13 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 14 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 14 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 15 | llm | invented_args | plan_route: [5, 5] is not a delivery stop; stops are [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]] |
| 15 | llm | ignored_constraint | returned a plan although the request names a non-existent stop |
| 15 | llm+val | invented_args | plan_route: [5, 5] is not a delivery stop; stops are [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]] |
| 17 | llm | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 17 | llm | invented_args | plan status 'infeasible' but truth is 'ok' |
| 17 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'stop_order': [[17, 18], [4, 4], [6, 2], [3, 7], [13, 13]], 'avoid_terrain': ['mud']} |
| 17 | llm+val | invented_args | plan status 'infeasible' but truth is 'ok' |
| 18 | llm | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 18 | llm | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 18 | llm | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 18 | llm | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 18 | llm | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 18 | llm | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 18 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 18 | llm+val | invented_args | plan_route: stop [1] is not a [row, col] pair of integers |
| 18 | llm+val | invented_args | plan_route: stop [3] is not a [row, col] pair of integers |
| 18 | llm+val | invented_args | plan_route: stop [2] is not a [row, col] pair of integers |
| 18 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 18 | llm+val | invented_args | plan_route: added constraints the user never asked for: {'avoid_terrain': ['mud']} |
| 19 | llm | invented_args | check_fuel_feasibility: stop [5] is not a [row, col] pair of integers |
| 19 | llm | invented_args | check_fuel_feasibility: stop [4] is not a [row, col] pair of integers |
| 19 | llm | invented_args | check_fuel_feasibility: route step [13, 13]->[3, 7] is not between adjacent cells |
| 19 | llm | invented_args | check_fuel_feasibility: route must start at the depot [2, 18] |
| 19 | llm | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 19 | llm | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 19 | llm | ignored_constraint | delivery order [[13, 13], [17, 18], [6, 2], [4, 4], [3, 7]] breaks required [[13, 13], [3, 7]] |
| 19 | llm+val | invented_args | check_fuel_feasibility: stop [5] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | check_fuel_feasibility: stop [4] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | check_fuel_feasibility: route step [13, 13]->[3, 7] is not between adjacent cells |
| 19 | llm+val | invented_args | check_fuel_feasibility: route must start at the depot [2, 18] |
| 19 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | check_fuel_feasibility: stop [0] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | check_fuel_feasibility: stop [3] is not a [row, col] pair of integers |
| 19 | llm+val | invented_args | check_fuel_feasibility: route step [2, 18]->[13, 13] is not between adjacent cells |
| 19 | llm+val | invented_args | check_fuel_feasibility: route step [13, 13]->[3, 7] is not between adjacent cells |
| 19 | llm+val | ignored_constraint | fuel verdict None but truth is True |
| 19 | llm+val | ignored_constraint | plan status 'REJECTED by validation' but truth is 'ok' |
| 20 | llm | wrong_tool | called check_fuel_feasibility although not needed |
| 20 | llm | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 20 | llm | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 20 | llm | invented_args | check_fuel_feasibility: stop [5] is not a [row, col] pair of integers |
| 20 | llm | invented_args | check_fuel_feasibility: stop [4] is not a [row, col] pair of integers |
| 20 | llm | invented_args | check_fuel_feasibility: route step [13, 13]->[3, 7] is not between adjacent cells |
| 20 | llm | invented_args | check_fuel_feasibility: route must start at the depot [2, 18] |
| 20 | llm | ignored_constraint | delivery order [[13, 13], [17, 18], [6, 2], [4, 4], [3, 7]] breaks required [[13, 13], [3, 7]] |
| 20 | llm+val | wrong_tool | called check_fuel_feasibility although not needed |
| 20 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 20 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 20 | llm+val | invented_args | check_fuel_feasibility: stop [5] is not a [row, col] pair of integers |
| 20 | llm+val | invented_args | check_fuel_feasibility: stop [4] is not a [row, col] pair of integers |
| 20 | llm+val | invented_args | check_fuel_feasibility: route step [13, 13]->[3, 7] is not between adjacent cells |
| 20 | llm+val | invented_args | check_fuel_feasibility: route must start at the depot [2, 18] |
| 20 | llm+val | invented_args | plan_route: stop [5] is not a [row, col] pair of integers |
| 20 | llm+val | invented_args | plan_route: stop [4] is not a [row, col] pair of integers |
| 20 | llm+val | ignored_constraint | plan status 'REJECTED by validation' but truth is 'ok' |
