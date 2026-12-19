# Project Task 2: day-0 schedule from backtracking + MRV + FC

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Parcels in delivery order; (F) fragile, (H) hazmat; [trip c] = depot -> parcels -> depot cost (<= L). RECHARGE = the slot the vehicle spends in the depot's charging bay.

| Vehicle (capabilities) | Slot 0 | Slot 1 | Slot 2 | Slot 3 | Slot 4 | Slot 5 | Slot 6 | Slot 7 |
|---|---|---|---|---|---|---|---|---|
| V1 (fragile, standard) | P003 [trip 122] | P018 P045(F) [trip 233] | P017 P020(F) [trip 215] | P036 P001(F) [trip 201] | P002(F) P006(F) [trip 191] | P033 P035(F) [trip 217] | P031(F) [trip 227] | RECHARGE |
| V2 (fragile, hazmat, standard) | RECHARGE | P046(H) [trip 151] | P023(H) [trip 92] | P022(H) [trip 203] | P016(F) [trip 244] | P040 P029(H) [trip 250] | P010(H) [trip 218] | P038(H) [trip 82] |
| V3 (fragile, hazmat, standard) | P007(H) P021 [trip 217] | P024 P042 [trip 289] | P041(H) [trip 126] | P037(H) [trip 223] | P027(H) P019 [trip 205] | RECHARGE | P012(H) [trip 179] | P015 [trip 217] |
| V4 (hazmat, standard) | P011(H) [trip 88] | P047 [trip 217] | P043 [trip 243] | P028 [trip 227] | RECHARGE | P004(H) [trip 44] | P032(H) [trip 18] | P008 [trip 147] |
| V5 (standard) | P005 [trip 215] | P009 [trip 210] | P013 P030 [trip 260] | P014 P039 [trip 252] | P025 P026 [trip 252] | P034 [trip 179] | RECHARGE | P044 [trip 213] |
