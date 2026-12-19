# Part C: no rival vs chaser (smart) (30 games per row, seeds 'game-i', slip 0.18, Wilson 95% CIs)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Chaser (smart) = rival_type=smart, lair_mode=near_route, patrol=True, memory_turns=8, anti_loop=True. Anti-loop: penalty 15, 3-fold repetition -> 4-turn detour; the chaser does not mirror. Chaser depth 6 (Alpha-Beta) within 5 moves, road/grass only, sight 7. Game-mode turns = turns with the chaser within the trigger distance.

| Rival | Agent | Win [95% CI] | Draw [95% CI] | Loss [95% CI] | Captures/game | Game-mode turns/game | Loss reasons | Back-and-forth turns (mean longest run, max) | Turn-limit losses | Games where the rival never moved |
|---|---|---|---|---|---|---|---|---|---|---|
| No rival | Alpha-Beta, tuned | 10/30 = 33% [19, 51] | 0/30 = 0% [0, 11] | 20/30 = 67% [49, 81] | 0.00 ± 0.00 | 0.0 ± 0.0 | {'stranded (no fuel-feasible plan)': 20} | 2.8 (max 7) | 0 | - |
| No rival | Plan-only | 10/30 = 33% [19, 51] | 0/30 = 0% [0, 11] | 20/30 = 67% [49, 81] | 0.00 ± 0.00 | 0.0 ± 0.0 | {'stranded (no fuel-feasible plan)': 20} | 2.8 (max 7) | 0 | - |
| Chaser (smart) | Alpha-Beta, tuned | 0/30 = 0% [0, 11] | 3/30 = 10% [3, 26] | 27/30 = 90% [74, 97] | 1.10 ± 0.40 | 15.0 ± 4.6 | {'caught 3 times': 5, 'stranded (no fuel-feasible plan)': 22} | 0.7 (max 3) | 0 | 0/30 |
| Chaser (smart) | Plan-only | 0/30 = 0% [0, 11] | 0/30 = 0% [0, 11] | 30/30 = 100% [89, 100] | 1.77 ± 0.47 | 5.2 ± 1.3 | {'caught 3 times': 14, 'stranded (no fuel-feasible plan)': 16} | 0.0 (max 0) | 0 | 0/30 |
