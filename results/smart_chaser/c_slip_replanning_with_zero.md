# Part C: slip and replanning (30 games per slip value, tuned Alpha-Beta agent)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Plans (A*, Minimax, Alpha-Beta) assume every move succeeds; the simulator slips sideways with prob. p. Extra cost excludes capture penalties; plan = deterministic optimum (cost 268).

| Slip p | Win [95% CI] | Slips/game | Slip replans/game | Other replans/game | Extra cost vs plan (finished) | Extra fuel vs plan (finished) | Fuel failures | Captures within 2 turns of a slip |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 22/30 = 73% [56, 86] | 0.0 ± 0.0 | 0.0 ± 0.0 | 7.6 ± 0.7 | 202.6 ± 21.0 | 198.5 ± 27.1 | 8 | 0/0 |
| 0.18 | 1/30 = 3% [1, 17] | 13.2 ± 3.6 | 13.2 ± 3.6 | 6.2 ± 2.6 | 394.8 ± 220.2 | 402.0 ± 248.2 | 23 | 21/21 |
| 0.3 | 0/30 = 0% [0, 11] | 13.8 ± 4.6 | 13.8 ± 4.6 | 2.0 ± 1.0 | - | - | 28 | 17/17 |
| 0.5 | 0/30 = 0% [0, 11] | 8.8 ± 2.1 | 8.8 ± 2.1 | 0.4 ± 0.5 | - | - | 27 | 9/9 |
