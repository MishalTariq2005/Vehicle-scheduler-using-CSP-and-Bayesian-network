# Part E: ablation of our heuristic (30 seeded scenarios, A*, mean ± 95% CI)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Same scenarios as Part B (random start + 5 random stops; our stations, one-way streets, capacity 140).

| Heuristic variant | Nodes expanded | vs full | Runtime (ms) | Peak mem (KB) | h(start)/C* | Cost (all optimal) |
|---|---|---|---|---|---|---|
| Full (nearest + MST + fuel check) | 2625 ± 1083 | 1.00× | 137.3 ± 99.3 | 995 ± 428 | 0.792 ± 0.039 | 251.1 ± 27.6 |
| − fuel check (no Heavy-Cargo awareness) | 4222 ± 1805 | 1.61× | 146.0 ± 86.8 | 1485 ± 599 | 0.792 ± 0.039 | 251.1 ± 27.6 |
| − MST (nearest stop + fuel check) | 43999 ± 7999 | 16.76× | 1860.9 ± 350.9 | 16726 ± 2839 | 0.132 ± 0.037 | 251.1 ± 27.6 |
| − true costs (Manhattan×2 baseline) | 94580 ± 15897 | 36.03× | 3124.9 ± 561.7 | 29795 ± 4972 | 0.055 ± 0.014 | 251.1 ± 27.6 |
