# Part B: effect of each twist on the optimal plan (A*, our heuristic)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| Setting | Optimal cost | Moves | Delivery order | Station visits | Min fuel on plan | A* nodes |
|---|---|---|---|---|---|---|
| All twists on | 268.0 | 70 | S5 → S1 → S3 → S2 → S4 | 2 | 15 | 1691 |
| Heavy Cargo off | 228.0 | 54 | S1 → S5 → S3 → S2 → S4 | 1 | 110 | 322 |
| One-way off | 267.0 | 70 | S5 → S1 → S3 → S2 → S4 | 2 | 15 | 1875 |
| Fuel off (=> Heavy Cargo irrelevant) | 228.0 | 54 | S1 → S5 → S3 → S2 → S4 | 0 | - | 105 |
