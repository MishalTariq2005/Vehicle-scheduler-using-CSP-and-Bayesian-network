# Project Task 3: our rejection sampling vs exact inference

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Seeded. Accepted = samples that agree with the evidence; only they count, so rare evidence needs a larger n.

| Query | Samples n | Exact | Rejection sampling | |Error| | Accepted | Runtime (ms) |
|---|---|---|---|---|---|---|
| P(Delay | rain, rush hour) | 1,000 | 0.5080 | 0.5362 | 0.0282 | 69 (6.9%) | 8 |
| P(Delay | rain, rush hour) | 100,000 | 0.5080 | 0.5097 | 0.0017 | 6,064 (6.1%) | 517 |
| P(Delay | public event) | 1,000 | 0.5049 | 0.5333 | 0.0285 | 30 (3.0%) | 4 |
| P(Delay | public event) | 100,000 | 0.5049 | 0.5175 | 0.0126 | 2,715 (2.7%) | 631 |
| P(Delay | bad vehicle) | 1,000 | 0.5817 | 0.5871 | 0.0054 | 201 (20.1%) | 5 |
| P(Delay | bad vehicle) | 100,000 | 0.5817 | 0.5823 | 0.0006 | 20,672 (20.7%) | 510 |
| P(Congestion=high | Delay) | 1,000 | 0.5652 | 0.5616 | 0.0036 | 276 (27.6%) | 5 |
| P(Congestion=high | Delay) | 100,000 | 0.5652 | 0.5661 | 0.0009 | 28,224 (28.2%) | 505 |
| P(Congestion=high | Delay, bad vehicle) | 1,000 | 0.3296 | 0.3208 | 0.0089 | 106 (10.6%) | 4 |
| P(Congestion=high | Delay, bad vehicle) | 100,000 | 0.3296 | 0.3287 | 0.0009 | 11,970 (12.0%) | 499 |
| P(Delay) | 1,000 | 0.2818 | 0.2910 | 0.0092 | 1,000 (100.0%) | 5 |
| P(Delay) | 100,000 | 0.2818 | 0.2800 | 0.0018 | 100,000 (100.0%) | 479 |
