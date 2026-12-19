# Project Task 4: LLM dispatcher with 4 tools (plan_route, simulate, reschedule, query_risk)

Rimsha Irfan (470427) | Mishal Tariq (467741) | <Third Member Full Name> (486743)

Every argument is validated before a tool runs; a rejected call is sent back with the reasons and the LLM gets one retry. Temperature 0, replies cached in data/project_llm_cache.json.

| Model | Requests | Success [95% CI] | Requests with a wrong tool | with an invented value | with a wrong value | LLM seconds/request |
|---|---|---|---|---|---|---|
| qwen3:4b-instruct | 10 | 8/10 = 80% [49, 94] | 0 | 7 | 2 | 30 |
