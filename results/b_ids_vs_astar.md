# Part B: IDS vs A* (single-stop sub-problems of growing depth)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

IDS stores only its current path (depth+1 states). Memory limit = at most 300 states stored. Node budget for IDS = 300,000. IDS minimises MOVES, so its cost can exceed A*'s.

| Depth (moves) | Start->stop | IDS: status / nodes / peak / time | IDS without cycle check: status / nodes | A* ours: nodes / stored / peak | A* Manhattan: nodes / stored / peak | A* Manhattan, limit 300 states | UCS, limit 300 states | Cost IDS vs A* |
|---|---|---|---|---|---|---|---|---|
| 4 | (9, 13)->(13, 13) | ok / 28 / 10KB / 1ms | ok / 37 | 4 / 15 st / 4KB | 19 / 40 st / 8KB | ok | ok | 20.0 vs 20.0 |
| 6 | (9, 5)->(4, 4) | ok / 68 / 15KB / 1ms | ok / 142 | 6 / 19 st / 4KB | 20 / 42 st / 7KB | ok | ok | 34.0 vs 30.0 |
| 8 | (6, 2)->(3, 7) | ok / 320 / 27KB / 9ms | ok / 2092 | 8 / 24 st / 5KB | 13 / 29 st / 5KB | ok | ok | 28.0 vs 22.0 |
| 10 | (8, 10)->(4, 4) | ok / 2347 / 52KB / 52ms | ok / 44580 | 10 / 33 st / 5KB | 83 / 136 st / 25KB | ok | memory_limit | 52.0 vs 41.0 |
| 12 | (10, 8)->(3, 7) | ok / 5560 / 61KB / 97ms | ok / 167253 | 12 / 37 st / 5KB | 142 / 219 st / 37KB | ok | memory_limit | 49.0 vs 45.0 |
| 14 | (6, 12)->(6, 2) | ok / 7917 / 68KB / 140ms | node_limit / 300001 | 14 / 44 st / 8KB | 285 / 384 st / 78KB | memory_limit | memory_limit | 76.0 vs 69.0 |
| 16 | (15, 9)->(4, 4) | ok / 11858 / 68KB / 224ms | node_limit / 300001 | 16 / 49 st / 8KB | 463 / 610 st / 120KB | memory_limit | memory_limit | 70.0 vs 66.0 |
| 18 | (9, 10)->(17, 18) | ok / 185362 / 95KB / 3507ms | node_limit / 300001 | 20 / 59 st / 12KB | 776 / 1001 st / 209KB | memory_limit | memory_limit | 79.0 vs 73.0 |
