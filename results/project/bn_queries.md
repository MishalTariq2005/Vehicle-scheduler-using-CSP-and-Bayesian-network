# Project Task 3: exact inference on the learned network

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

| Query | Exact (pgmpy VE) | Why |
|---|---|---|
| P(Delay | rain, rush hour) | 0.5080 | the brief's example |
| P(Delay | public event) | 0.5049 | our extra cause 1 |
| P(Delay | bad vehicle) | 0.5817 | our extra cause 2 |
| P(Congestion=high | Delay) | 0.5652 | explaining away (before) |
| P(Congestion=high | Delay, bad vehicle) | 0.3296 | explaining away (after): the bad vehicle explains the delay |
| P(Delay) | 0.2818 | prior, no evidence |
