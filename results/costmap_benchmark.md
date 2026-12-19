# Cost-map benchmark

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Both versions produce identical arrays (asserted). Times are best of 7 repeats, per call.

| Grid | Vectorised (µs) | Python loop (µs) | Speed-up |
|---|---|---|---|
| 20×20 (ours) | 12.7 | 87.3 | 6.9× |
| 40×40 | 24.0 | 281.8 | 11.7× |
| 100×100 | 53.8 | 2190.9 | 40.8× |
| 200×200 | 87.5 | 9814.0 | 112.2× |
| 500×500 | 3225.1 | 82183.7 | 25.5× |
