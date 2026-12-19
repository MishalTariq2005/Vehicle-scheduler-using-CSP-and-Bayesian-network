# Part B: all planners on instance fb8c20d6

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

State = (pos, delivered set, fuel). Optimal cost = 268.0. DLS/IDS node budget = 300,000.

| Algorithm | Status | Cost | Moves | Nodes expanded | Runtime (ms) | Peak mem (KB) | Gap vs optimal |
|---|---|---|---|---|---|---|---|
| BFS | ok | 306.0 | 68 | 41267 | 1015 | 6334 | 14.2% |
| DLS (limit=68) | node_limit | - | - | 300001 | 16729 | 151 | - |
| IDS | node_limit | - | - | 300001 | 13331 | 167 | - |
| UCS (h=0) | ok | 268.0 | 70 | 57121 | 2965 | 16389 | 0.0% |
| A* Manhattan×2 | ok | 268.0 | 70 | 44290 | 2553 | 15854 | 0.0% |
| A* farthest×2 | ok | 268.0 | 70 | 37074 | 2494 | 10924 | 0.0% |
| A* ours (no fuel check) | ok | 268.0 | 70 | 2933 | 212 | 1002 | 0.0% |
| A* ours | ok | 268.0 | 70 | 1691 | 155 | 559 | 0.0% |
| Weighted A* ours w=1.2 | ok | 274.0 | 72 | 1675 | 128 | 526 | 2.2% |
| Weighted A* ours w=5 | ok | 276.0 | 70 | 1952 | 141 | 710 | 3.0% |
| Weighted A* Manhattan w=3 | ok | 274.0 | 68 | 31379 | 1648 | 10037 | 2.2% |
| Greedy ours | ok | 453.0 | 106 | 1963 | 72 | 680 | 69.0% |
