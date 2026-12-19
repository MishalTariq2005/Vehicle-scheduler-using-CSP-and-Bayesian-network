# Project Task 4: schedule changes during day 0 (C2)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Past slots are never changed; 'Moved' = parcels whose (vehicle, slot) changed (first 12 shown).

| From slot | Why | Solver | Parcels scheduled | Newly scheduled | Moved | Recharge slots |
|---|---|---|---|---|---|---|
| 0 | start of day | MRV+FC | 47 | P001, P002, P003, P004, P005, P006, P007, P008, P009, P010, P011, P012 | - | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 1 | missed parcels | MRV+FC | 47 | - | P038, P042 | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 2 | missed parcels | MRV+FC | 47 | - | P004, P032, P038 | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 3 | missed parcels | MRV+FC | 47 | - | P004, P006 | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 3 | rush_parcel: +4 parcels | MRV+FC | 51 | R3-001, R3-002, R3-003, R3-004 | P002, P021 | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 5 | road_closure: segment west | MRV+FC | 45 | - | - | V1:7, V2:0, V3:4, V4:5, V5:6 |
| 6 | rival_swarm: +4 rival moves | MRV+FC | 45 | - | - | V1:7, V2:0, V3:4, V4:5, V5:6 |
