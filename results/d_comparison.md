# Part D: LLM dispatcher vs direct planner (20 requests)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Same first LLM reply in both LLM modes (temperature 0). Without validation, invalid arguments are silently dropped; with validation they are rejected with an explanation and the LLM gets one retry.

| Agent | Success [95% CI] | Mean cost (successful plans) | Tool calls/request | LLM calls/request | LLM seconds/request | Requests with wrong tool | with invented args | with ignored constraint |
|---|---|---|---|---|---|---|---|---|
| Direct planner (hand-written calls) | 20/20 = 100% [84, 100] | 284.8 | 1.10 | 0.00 | 0 | 0 | 0 | 0 |
| LLM qwen3:4b-instruct, no validation | 10/20 = 50% [30, 70] | 295.7 | 1.20 | 1.00 | 23 | 1 | 15 | 4 |
| LLM qwen3:4b-instruct + validation layer | 11/20 = 55% [34, 74] | 296.9 | 1.50 | 1.30 | 31 | 1 | 15 | 3 |
