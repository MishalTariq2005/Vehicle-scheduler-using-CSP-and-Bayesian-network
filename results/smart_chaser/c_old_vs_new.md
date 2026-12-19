# Part C (project Task 1): old vs new tuned weights, 30 games each vs the smart chaser (seeds 'game-i', Wilson 95% CIs)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Same games, seeds and rival; only the evaluation weights differ.

| Agent | Weights | Win [95% CI] | Draw [95% CI] | Loss [95% CI] | Captures/game | Slip replans/game | Evade replans/game | All replans/game | Games with a replan | Alpha-Beta nodes/game |
|---|---|---|---|---|---|---|---|---|---|---|
| Old tuned (zeros allowed) | chase=0.0, progress=1.0, cargo=2.0, fuel=0.0, escape=1.0 | 1/30 = 3% [1, 17] | 3/30 = 10% [3, 26] | 26/30 = 87% [70, 95] | 0.70 ± 0.36 | 13.2 ± 3.6 | 6.2 ± 2.6 | 19.4 ± 5.8 | 30/30 | 1578 ± 594 |
| New tuned (all 5 > 0) | chase=0.25, progress=1.0, cargo=1.0, fuel=1.0, escape=0.5 | 0/30 = 0% [0, 11] | 3/30 = 10% [3, 26] | 27/30 = 90% [74, 97] | 1.10 ± 0.40 | 13.5 ± 2.8 | 7.0 ± 2.3 | 20.5 ± 4.7 | 30/30 | 1459 ± 450 |
