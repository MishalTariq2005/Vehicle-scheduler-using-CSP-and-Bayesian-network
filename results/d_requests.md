# Part D: per-request results

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| # | Level | Request | Truth | LLM (no validation) | LLM + validation |
|---|---|---|---|---|---|
| 1 | easy | Plan the cheapest route that delivers all five parcels. | plan ok, cost 268.0 | FAIL | FAIL |
| 2 | easy | Plan a delivery route using uniform-cost search. | plan ok, cost 268.0 | OK (cost 268.0) | OK (cost 268.0) |
| 3 | easy | Plan a route with breadth-first search. | plan ok, cost 306.0 | OK (cost 306.0) | OK (cost 306.0) |
| 4 | easy | Deliver stop 5 first. | plan ok, cost 268.0 | OK (cost 307.0) | OK (cost 311.0) |
| 5 | easy | Please avoid ford cells. | plan ok, cost 268.0 | FAIL | FAIL |
| 6 | medium | Avoid mud on the route. | plan ok, cost 307.0 | OK (cost 307.0) | OK (cost 307.0) |
| 7 | medium | Make sure the robot still has at least 10 fuel when it finishes. | plan ok, cost 268.0 | FAIL | FAIL |
| 8 | medium | Deliver stop (4,4) first. | plan infeasible | OK | OK |
| 9 | medium | First go to (13,13), then (17,18), then deliver the rest. | plan ok, cost 268.0 | OK (cost 307.0) | OK (cost 311.0) |
| 10 | medium | Never drive against one-way streets, and deliver (13,13) and then (6,2) before the others. | plan ok, cost 286.0 | FAIL (cost 307.0) | FAIL (cost 307.0) |
| 11 | medium | Is the delivery order (3,7), (4,4), (6,2), (13,13), (17,18) possible with our fuel? | feasible=False | OK | OK |
| 12 | hard | Avoid mud and finish with at least 20 fuel. | plan ok, cost 307.0 | FAIL | FAIL |
| 13 | hard | Plan the route and then simulate 15 steps of driving. | plan ok, cost 268.0; simulate: running | FAIL | FAIL |
| 14 | hard | Can we finish all deliveries for a total cost under 250? | plan infeasible | OK | OK |
| 15 | hard | Deliver to (5,5) first. | invalid request (not a stop) | FAIL | OK |
| 16 | hard | Avoid both mud and ford, and deliver stop 5 first. | plan ok, cost 268.0 | OK (cost 268.0) | OK (cost 268.0) |
| 17 | hard | Finish the deliveries with at least 120 fuel left. | plan ok, cost 325.0 | FAIL | FAIL |
| 18 | very hard | Deliver in the order 5, 1, 3, 2, 4 and keep at least 15 fuel at the end. | plan ok, cost 268.0 | OK (cost 307.0) | OK (cost 307.0) |
| 19 | very hard | Check whether delivering (13,13) first and then (3,7) is fuel-feasible; if it is, plan that route avoiding ford. | feasible=True; plan ok, cost 286.0 | FAIL (cost 268.0) | FAIL |
| 20 | very hard | Deliver (13,13) first, then (3,7), avoid mud, finish with at least 30 fuel, keep the cost under 400, and simulate 20 steps. | plan ok, cost 328.0; simulate: stranded | FAIL (cost 307.0) | FAIL |
