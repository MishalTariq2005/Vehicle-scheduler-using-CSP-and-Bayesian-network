# Part B: 30 seeded scenarios (mean ± 95% CI)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Each scenario: random start + 5 random stops on our map (stations, one-way streets, capacity 140 kept), seeded from our CMS IDs. Node budget: 2,000,000 for BFS and the best-first rows, 300,000 for DLS/IDS (as in b_main). Cost and gap are over the runs that finished; '# worse plans' counts finished runs costlier than A* ours.

| Configuration | Nodes expanded | Runtime (ms) | Peak mem (KB) | Cost | Gap vs optimal (%) | # worse plans | Budget hit |
|---|---|---|---|---|---|---|---|
| BFS | 97828 ± 18240 | 2496.4 ± 514.5 | 17178 ± 3260 | 269.1 ± 30.3 | 6.98 ± 1.20 | 29/30 | budget hit 0/30 |
| DLS (limit = BFS moves) | 300001 ± 0 | 14060.5 ± 1171.0 | 106 ± 10 | - | - | 0/0 | budget hit 30/30 |
| IDS | 300001 ± 0 | 11557.5 ± 743.6 | 211 ± 38 | - | - | 0/0 | budget hit 30/30 |
| UCS (h=0) | 122163 ± 18985 | 5621.3 ± 1041.2 | 35618 ± 5884 | 251.1 ± 27.6 | 0.00 ± 0.00 | 0/30 | budget hit 0/30 |
| A* Manhattan×2 | 94580 ± 15897 | 6163.6 ± 1248.8 | 29797 ± 4974 | 251.1 ± 27.6 | 0.00 ± 0.00 | 0/30 | budget hit 0/30 |
| A* farthest×2 | 74642 ± 14257 | 4671.7 ± 990.8 | 23351 ± 4039 | 251.1 ± 27.6 | 0.00 ± 0.00 | 0/30 | budget hit 0/30 |
| A* ours (no fuel check) | 4222 ± 1805 | 242.8 ± 113.9 | 1478 ± 597 | 251.1 ± 27.6 | 0.00 ± 0.00 | 0/30 | budget hit 0/30 |
| A* ours | 2625 ± 1083 | 224.6 ± 103.9 | 999 ± 431 | 251.1 ± 27.6 | 0.00 ± 0.00 | 0/30 | budget hit 0/30 |
| Weighted A* ours w=1.2 | 1911 ± 939 | 153.9 ± 81.1 | 711 ± 386 | 251.9 ± 27.6 | 0.31 ± 0.31 | 8/30 | budget hit 0/30 |
| Weighted A* ours w=5 | 1189 ± 815 | 81.2 ± 52.9 | 386 ± 269 | 269.1 ± 30.3 | 6.97 ± 2.38 | 28/30 | budget hit 0/30 |
| Weighted A* Manhattan w=3 | 76010 ± 14797 | 4755.3 ± 1040.1 | 25963 ± 5226 | 256.6 ± 27.8 | 2.27 ± 0.87 | 23/30 | budget hit 0/30 |
| Greedy ours | 1280 ± 639 | 86.3 ± 45.9 | 421 ± 235 | 408.8 ± 55.9 | 64.43 ± 16.61 | 30/30 | budget hit 0/30 |
