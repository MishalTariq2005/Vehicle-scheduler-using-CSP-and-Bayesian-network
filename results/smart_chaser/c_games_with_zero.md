# Part C: 30 games per agent vs the chaser (seeds 'game-i', Wilson 95% CIs)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Win = all delivered, never caught. Draw = all delivered, caught 1-2 times (+30 cost each). Loss = caught 3 times, out of fuel / stranded, or 250-turn limit.

| Agent | Win [95% CI] | Draw [95% CI] | Loss [95% CI] | Captures/game | Cost (finished games) | Game-mode turns/game | Loss reasons |
|---|---|---|---|---|---|---|---|
| Alpha-Beta, tuned weights | 1/30 = 3% [1, 17] | 3/30 = 10% [3, 26] | 26/30 = 87% [70, 95] | 0.70 ± 0.36 | 685.2 ± 229.0 | 14.1 ± 5.3 | {'caught 3 times': 3, 'stranded (no fuel-feasible plan)': 23} |
| Alpha-Beta, hand-picked weights | 0/30 = 0% [0, 11] | 1/30 = 3% [1, 17] | 29/30 = 97% [83, 99] | 1.57 ± 0.45 | - | 15.5 ± 4.6 | {'caught 3 times': 9, 'stranded (no fuel-feasible plan)': 20} |
| Alpha-Beta, tuned, NO fuel reserve | 3/30 = 10% [3, 26] | 1/30 = 3% [1, 17] | 26/30 = 87% [70, 95] | 0.70 ± 0.39 | 629.0 ± 112.6 | 13.0 ± 3.7 | {'caught 3 times': 3, 'stranded (no fuel-feasible plan)': 23} |
| Plan-only (ignores chaser) | 0/30 = 0% [0, 11] | 0/30 = 0% [0, 11] | 30/30 = 100% [89, 100] | 1.77 ± 0.47 | - | 0.0 ± 0.0 | {'caught 3 times': 14, 'stranded (no fuel-feasible plan)': 16} |
