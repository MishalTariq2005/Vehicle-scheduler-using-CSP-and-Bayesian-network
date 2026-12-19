# Project Task 4: C0 / C1 / C2 over 10 seeded days, with the disruptions (mean ± 95% CI)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Disruptions: slot 3 rush_parcel (4), slot 5 road_closure (3), slot 6 rival_swarm (4). On-time = delivered inside its window and within the slot length L after any delay. Days use seeds 'ct-day-k' / 'ct-world-k' and parcels 'parcels-day-(100+k)'; the same days for every configuration.

| Configuration | Days | On-time delivery rate | Total route cost | Rival interceptions | Delivered | Undeliverable (closure) | Stranded trips | Delayed trips |
|---|---|---|---|---|---|---|---|---|
| C0: OEL planner only (greedy assignment, plain costs) | 10 | 0.769 ± 0.036 | 8318 ± 315 | 3.00 ± 0.95 | 43.0 ± 1.2 | 8.0 ± 1.2 | 4.6 ± 1.4 | 13.2 ± 2.8 |
| C1: C0 + CSP scheduling | 10 | 0.769 ± 0.027 | 7429 ± 356 | 4.20 ± 2.56 | 44.2 ± 1.3 | 6.8 ± 1.3 | 3.8 ± 1.7 | 10.8 ± 2.1 |
| C2: C1 + risk-aware costs | 10 | 0.796 ± 0.026 | 7192 ± 369 | 2.40 ± 1.40 | 44.4 ± 1.1 | 6.6 ± 1.1 | 3.6 ± 1.0 | 10.8 ± 2.3 |
