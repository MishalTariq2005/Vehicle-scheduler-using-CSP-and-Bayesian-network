# Project Task 4: dispatcher, per request

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| # | Request | Correct tool calls (truth) | Truth result | LLM first reply | LLM retry | Verdict |
|---|---|---|---|---|---|---|
| 1 | Deliver stop 3 first. | plan_route({"stop_order": [[6, 2]]}) | infeasible | plan_route({"stop_order": [], "avoid_terrain": [], "min_final_fuel": 0, "algorithm": "greedy", "risk_aware": false, "slot": 0, "weather": "clear"}) | - | FAIL |
| 2 | Is the east corridor risky now? | query_risk({"segment": "east"}) | ok | query_risk({"segment": "east", "weather": "clear", "rush_hour": true}) | query_risk({"segment": "east", "slot": 3, "weather": "clear"}) | OK |
| 3 | Vehicle 4 broke down, reschedule. | reschedule({"action": "vehicle_breakdown", "vehicle": 4}) | ok | reschedule({"action": "vehicle_breakdown", "vehicle": 4, "slot": 1}) | - | OK |
| 4 | What's the delay risk in rain at rush hour? | query_risk({"weather": "rain", "rush_hour": true}) | ok | query_risk({"segment": "", "cell": [0, 0], "slot": 1, "weather": "rain", "rush_hour": true, "public_event": false, "vehicle_condition": "standard"}) | query_risk({"slot": 1, "weather": "rain", "rush_hour": true}) | OK |
| 5 | The west road segment is closed. Reschedule today's parcels. | reschedule({"action": "close_segment", "segment": "west"}) | ok | reschedule({"action": "close_segment", "segment": "west", "slot": 0}) | - | OK |
| 6 | A new fragile parcel must go to cell (9, 5) in slots 4 to 5; fit it into the schedule. | reschedule({"action": "add_parcel", "cell": [9, 5], "parcel_class": "fragile", "window": [4, 5]}) | ok | reschedule({"action": "add_parcel", "cell": [9, 5], "parcel_class": "fragile", "window": [4, 5]}) | - | OK |
| 7 | Run the simulation for day 2 with plain CSP scheduling (C1). | simulate({"day": 2, "config": "C1"}) | ok | simulate({"day": 2, "config": "C1"}) | - | OK |
| 8 | Plan a risk-aware route for slot 1 in the rain. | plan_route({"risk_aware": true, "slot": 1, "weather": "rain"}) | ok | plan_route({"stop_order": [], "avoid_terrain": [], "min_final_fuel": 0, "algorithm": "risk_aware", "risk_aware": true, "slot": 1, "weather": "rain"}) | plan_route({"stop_order": [], "avoid_terrain": [], "min_final_fuel": 0, "algorithm": "astar", "risk_aware": true, "slot": 1, "weather": "rain"}) | OK |
| 9 | If a vehicle is in bad condition during a public event, how likely is a delay? | query_risk({"vehicle_condition": "bad", "public_event": true}) | ok | query_risk({"segment": "", "cell": [], "slot": 0, "weather": "", "rush_hour": false, "public_event": true, "vehicle_condition": "bad"}) | - | OK |
| 10 | Vehicle 7 broke down, reschedule. | reschedule({"action": "vehicle_breakdown", "vehicle": 7}) | REJECTED (invalid request) | reschedule({"action": "vehicle_breakdown", "vehicle": 7, "slot": 0}) | reschedule({"action": "vehicle_breakdown", "vehicle": 1, "slot": 0}) | FAIL |
