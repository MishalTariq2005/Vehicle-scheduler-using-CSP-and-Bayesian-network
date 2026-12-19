# Project Task 2: CSP solvers on the daily and stress-test instances

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

L = 306 cost units per slot, capacity 4, 1 charging bay(s), 8 slots. Budget: 1,000,000 assignments or 60 s (backtracking); 20,000 steps x 5 restarts (min-conflicts). Assignments tried = values given to a variable (min-conflicts: greedy start + one per step).

| Instance | Method | Solved | Status | Assignments tried | Backtracks | Runtime (s) | Conflicts left | Violations in returned schedule |
|---|---|---|---|---|---|---|---|---|
| daily (47 parcels) | Backtracking + MRV + FC | yes | solved | 52 | 0 | 0.45 | 0 | 0 |
| daily (47 parcels) | Plain backtracking | yes | solved | 52 | 0 | 0.11 | 0 | 0 |
| daily (47 parcels) | Min-conflicts | yes | solved | 52 | - | 0.34 | 0 | 0 |
| stress test (139 parcels) | Backtracking + MRV + FC | no | budget hit | 433232 | 433100 | 60.00 | - | - |
| stress test (139 parcels) | Plain backtracking | no | budget hit | 1000001 | 999921 | 9.44 | - | - |
| stress test (139 parcels) | Min-conflicts | no | 7 conflicts left | 100720 | - | 58.13 | 7 | 7 |
