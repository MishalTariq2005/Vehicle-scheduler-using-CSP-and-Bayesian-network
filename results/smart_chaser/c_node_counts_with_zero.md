# Part C: node counts (mean over 40 real game-mode positions)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Depth = plies (one ply = one player's move). Rival depth from the instance = 6.

| Depth (plies) | Minimax nodes | Alpha-Beta (no ordering) | Saved | Alpha-Beta (our ordering) | Saved | Minimax ms/move | Alpha-Beta ms/move | Same value & move |
|---|---|---|---|---|---|---|---|---|
| 2 | 10 | 9 | 13.6% | 9 | 14.5% | 0.1 | 0.1 | 40/40 |
| 3 | 28 | 21 | 25.0% | 20 | 30.3% | 0.3 | 0.3 | 40/40 |
| 4 | 63 | 38 | 40.3% | 34 | 46.4% | 0.6 | 0.4 | 40/40 |
| 5 | 171 | 74 | 57.0% | 63 | 63.2% | 1.9 | 0.9 | 40/40 |
| 6 | 402 | 125 | 68.9% | 101 | 74.8% | 4.8 | 1.6 | 40/40 |
