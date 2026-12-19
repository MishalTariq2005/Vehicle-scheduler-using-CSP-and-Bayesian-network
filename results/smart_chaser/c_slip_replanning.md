# Part C: slip and replanning (30 games per slip value, tuned Alpha-Beta agent)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Plans (A*, Minimax, Alpha-Beta) assume every move succeeds; the simulator slips sideways with prob. p. Extra cost excludes capture penalties; plan = deterministic optimum (cost 268).

| Slip p | Win [95% CI] | Slips/game | Slip replans/game | Other replans/game | Extra cost vs plan (finished) | Extra fuel vs plan (finished) | Fuel failures | Captures within 2 turns of a slip |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 30/30 = 100% [89, 100] | 0.0 ± 0.0 | 0.0 ± 0.0 | 14.9 ± 0.8 | 282.9 ± 16.5 | 290.0 ± 21.6 | 0 | 0/0 |
| 0.18 | 0/30 = 0% [0, 11] | 13.5 ± 2.8 | 13.5 ± 2.8 | 7.0 ± 2.3 | 353.0 ± 520.7 | 370.7 ± 502.0 | 22 | 32/33 |
| 0.3 | 0/30 = 0% [0, 11] | 14.5 ± 5.0 | 14.5 ± 5.0 | 2.8 ± 1.4 | - | - | 27 | 20/22 |
| 0.5 | 0/30 = 0% [0, 11] | 8.9 ± 2.2 | 8.9 ± 2.2 | 0.3 ± 0.4 | - | - | 28 | 7/7 |
