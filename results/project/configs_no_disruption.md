# Project Task 4: C0 / C1 / C2 over the same 10 days WITHOUT disruptions (mean ± 95% CI)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Same seeds as configs.md; no rush parcels, no road closure, no rival swarm.

| Configuration | Days | On-time delivery rate | Total route cost | Rival interceptions | Delivered | Undeliverable (closure) | Stranded trips | Delayed trips |
|---|---|---|---|---|---|---|---|---|
| C0: OEL planner only (greedy assignment, plain costs) | 10 | 0.809 ± 0.048 | 9142 ± 466 | 7.40 ± 3.79 | 44.9 ± 1.9 | 0.0 ± 0.0 | 8.0 ± 2.5 | 14.7 ± 3.2 |
| C1: C0 + CSP scheduling | 10 | 0.849 ± 0.047 | 8000 ± 417 | 5.70 ± 2.24 | 44.6 ± 1.4 | 0.0 ± 0.0 | 7.2 ± 2.4 | 12.1 ± 2.3 |
| C2: C1 + risk-aware costs | 10 | 0.877 ± 0.044 | 7838 ± 494 | 8.70 ± 5.00 | 45.3 ± 1.1 | 0.0 ± 0.0 | 5.8 ± 2.4 | 11.4 ± 1.9 |
