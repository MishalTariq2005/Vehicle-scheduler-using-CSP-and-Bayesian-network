# Part C: the robot WITHOUT a rival (30 games per row, seeds 'game-i', tuned A* replanning)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

No chaser, no game search, no captures: only slip, fuel + charging stations, one-way streets, Heavy Cargo and replanning after every slip (with the fuel-reserve rule). Plan = deterministic optimum for that capacity.

| Slip p | Fuel capacity | Win [95% CI] | Loss [95% CI] | Loss reasons | Slips/game | Fuel left (finished) | Extra cost vs plan (finished) | Parcels delivered/game |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 140 | 30/30 = 100% [89, 100] | 0/30 = 0% [0, 11] | {} | 0.0 ± 0.0 | 60.0 ± 0.0 | 6.0 ± 0.0 | 5.0 ± 0.0 |
| 0.18 | 140 | 10/30 = 33% [19, 51] | 20/30 = 67% [49, 81] | {'stranded (no fuel-feasible plan)': 20} | 11.2 ± 1.8 | 40.4 ± 11.5 | 99.3 ± 35.9 | 2.7 ± 0.7 |
| 0.3 | 140 | 2/30 = 7% [2, 21] | 28/30 = 93% [79, 98] | {'stranded (no fuel-feasible plan)': 28} | 14.7 ± 3.8 | 32.0 ± 50.8 | 267.5 ± 984.7 | 1.1 ± 0.5 |
| 0.0 | 170 | 30/30 = 100% [89, 100] | 0/30 = 0% [0, 11] | {} | 0.0 ± 0.0 | 90.0 ± 0.0 | 6.0 ± 0.0 | 5.0 ± 0.0 |
| 0.18 | 170 | 18/30 = 60% [42, 75] | 12/30 = 40% [25, 58] | {'stranded (no fuel-feasible plan)': 12} | 11.9 ± 2.5 | 71.7 ± 10.7 | 147.3 ± 21.0 | 3.4 ± 0.8 |
| 0.3 | 170 | 6/30 = 20% [10, 37] | 24/30 = 80% [63, 90] | {'stranded (no fuel-feasible plan)': 24} | 17.2 ± 3.4 | 48.0 ± 24.4 | 242.2 ± 44.5 | 1.9 ± 0.7 |
| 0.0 | 200 | 30/30 = 100% [89, 100] | 0/30 = 0% [0, 11] | {} | 0.0 ± 0.0 | 120.0 ± 0.0 | 0.0 ± 0.0 | 5.0 ± 0.0 |
| 0.18 | 200 | 19/30 = 63% [46, 78] | 11/30 = 37% [22, 54] | {'stranded (no fuel-feasible plan)': 11} | 11.5 ± 2.0 | 122.4 ± 15.5 | 96.7 ± 28.9 | 3.8 ± 0.6 |
| 0.3 | 200 | 2/30 = 7% [2, 21] | 28/30 = 93% [79, 98] | {'stranded (no fuel-feasible plan)': 28} | 17.2 ± 4.5 | 76.0 ± 101.6 | 257.0 ± 1385.0 | 1.4 ± 0.6 |
