# Project Task 3: probability tables learned by counting (5,000 true-world runs, Laplace +1)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

States: Weather clear/rain, RushHour no/yes, PublicEvent no/yes, VehicleCondition good/bad, Congestion low/high, Delay no/yes. State 0 is the first of each pair. The last column is the hidden world's value, for checking only (the planner never sees it).

| Node | Parents | Runs with these parents | P(state 0) | P(state 1) | Sum | Hidden true P(state 1) |
|---|---|---|---|---|---|---|
| Weather | (none) | 5000 | 0.697 | 0.303 | 1.000 | 0.300 |
| RushHour | (none) | 5000 | 0.797 | 0.203 | 1.000 | - |
| PublicEvent | (none) | 5000 | 0.973 | 0.027 | 1.000 | - |
| VehicleCondition | (none) | 5000 | 0.794 | 0.206 | 1.000 | - |
| Congestion | Weather=clear, RushHour=no, PublicEvent=no | 2696 | 0.914 | 0.086 | 1.000 | 0.080 |
| Congestion | Weather=clear, RushHour=no, PublicEvent=yes | 94 | 0.240 | 0.760 | 1.000 | 0.724 |
| Congestion | Weather=clear, RushHour=yes, PublicEvent=no | 682 | 0.480 | 0.520 | 1.000 | 0.494 |
| Congestion | Weather=clear, RushHour=yes, PublicEvent=yes | 15 | 0.412 | 0.588 | 1.000 | 0.848 |
| Congestion | Weather=rain, RushHour=no, PublicEvent=no | 1171 | 0.670 | 0.330 | 1.000 | 0.310 |
| Congestion | Weather=rain, RushHour=no, PublicEvent=yes | 24 | 0.231 | 0.769 | 1.000 | 0.793 |
| Congestion | Weather=rain, RushHour=yes, PublicEvent=no | 315 | 0.404 | 0.596 | 1.000 | 0.620 |
| Congestion | Weather=rain, RushHour=yes, PublicEvent=yes | 3 | 0.200 | 0.800 | 1.000 | 0.886 |
| Delay | Congestion=low, VehicleCondition=good, Weather=clear | 2242 | 0.963 | 0.037 | 1.000 | 0.040 |
| Delay | Congestion=low, VehicleCondition=good, Weather=rain | 728 | 0.823 | 0.177 | 1.000 | 0.184 |
| Delay | Congestion=low, VehicleCondition=bad, Weather=clear | 578 | 0.514 | 0.486 | 1.000 | 0.472 |
| Delay | Congestion=low, VehicleCondition=bad, Weather=rain | 189 | 0.372 | 0.628 | 1.000 | 0.551 |
| Delay | Congestion=high, VehicleCondition=good, Weather=clear | 532 | 0.438 | 0.562 | 1.000 | 0.568 |
| Delay | Congestion=high, VehicleCondition=good, Weather=rain | 470 | 0.358 | 0.642 | 1.000 | 0.633 |
| Delay | Congestion=high, VehicleCondition=bad, Weather=clear | 135 | 0.234 | 0.766 | 1.000 | 0.762 |
| Delay | Congestion=high, VehicleCondition=bad, Weather=rain | 126 | 0.242 | 0.758 | 1.000 | 0.798 |
