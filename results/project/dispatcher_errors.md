# Project Task 4: every case where the LLM chose a wrong tool or invented a value

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| # | Error type | Detail |
|---|---|---|
| 1 | invented_value | plan_route: added values the user never gave: {'algorithm': 'greedy', 'slot': 0, 'weather': 'clear'} |
| 1 | wrong_value | plan_route: got {'stop_order': None}, wanted {'stop_order': [[6, 2]]} |
| 2 | invented_value | query_risk: for a segment or a cell give only slot and weather (rush hour and the event zone come from the map); rush_hour, public_event and vehicle_condition are for a query without a place |
| 2 | invented_value | query_risk: added values the user never gave: {'slot': 3, 'weather': 'clear'} |
| 3 | invented_value | reschedule: added values the user never gave: {'slot': 1} |
| 4 | invented_value | query_risk: cell [0, 0] is an obstacle |
| 4 | invented_value | query_risk: vehicle_condition 'standard' is not valid; use one of ['good', 'bad'] |
| 4 | invented_value | query_risk: for a segment or a cell give only slot and weather (rush hour and the event zone come from the map); rush_hour, public_event and vehicle_condition are for a query without a place |
| 4 | invented_value | query_risk: added values the user never gave: {'slot': 1} |
| 8 | invented_value | plan_route: algorithm 'risk_aware' is not valid; use one of ['astar', 'ucs', 'bfs', 'greedy'] |
| 9 | invented_value | query_risk: added values the user never gave: {'slot': 0, 'rush_hour': False} |
| 10 | invented_value | reschedule: vehicle 7 must be an integer 1..5 |
| 10 | wrong_value | executed reschedule({"action": "vehicle_breakdown", "vehicle": 1, "slot": 0}) for an invalid request |
