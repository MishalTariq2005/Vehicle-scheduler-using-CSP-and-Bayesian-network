# Part C: node counts (mean over 40 real game-mode positions)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Depth = plies (one ply = one player's move). Rival depth from the instance = 6.

| Depth (plies) | Minimax nodes | Alpha-Beta (no ordering) | Saved | Alpha-Beta (our ordering) | Saved | Minimax ms/move | Alpha-Beta ms/move | Same value & move |
|---|---|---|---|---|---|---|---|---|
| 2 | 11 | 9 | 16.3% | 9 | 17.0% | 0.1 | 0.1 | 40/40 |
| 3 | 30 | 22 | 26.5% | 19 | 34.8% | 0.2 | 0.2 | 40/40 |
| 4 | 69 | 40 | 41.8% | 33 | 52.5% | 0.4 | 0.2 | 40/40 |
| 5 | 190 | 78 | 58.7% | 60 | 68.4% | 1.2 | 0.5 | 40/40 |
| 6 | 454 | 136 | 70.0% | 96 | 78.9% | 3.1 | 0.9 | 40/40 |
