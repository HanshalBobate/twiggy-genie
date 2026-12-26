# Official Live-LLM Evaluation Report (`OFFICIAL_LLM_EVALUATION_REPORT.md`)

- **Model**: `openai/gpt-oss-120b` (live Groq API + real `/mcp` Streamable HTTP)
- **Sampling**: Stratified 13 unique intent templates (IDs 1..13) from official 40-intent intents.json to respect Groq 8,000 TPM free tier; remaining IDs 14..40 repeat templates 7..13 across cities.
- **Task success rate**: **12/13 (92.31%)**
- **Constraint violations**: **0**
- **Avg MCP tool calls**: **1.77**
- **Avg latency**: **10415.54 ms**
- **Tokens**: prompt `42211`, completion `5702`, total **`47913`**
- **Estimated cost**: *Unavailable* (pricing env vars unset — never fabricated).
- **Failed IDs**: `[9]`

| ID | City | Diet | Result | Calls | Tokens | Latency | Error / Note |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | Bengaluru | veg | PASS | 1 | 2425 | 3212 ms | ok |
| 2 | Mumbai | jain | PASS | 6 | 8746 | 4743 ms | ok |
| 3 | Chennai | nonveg | PASS | 0 | 1038 | 2080 ms | ok |
| 4 | Delhi | veg | PASS | 1 | 2750 | 3193 ms | ok |
| 5 | Pune | veg | PASS | 1 | 2338 | 19456 ms | ok |
| 6 | Bengaluru | nonveg | PASS | 2 | 3174 | 11550 ms | ok |
| 7 | Bengaluru | veg | PASS | 2 | 5169 | 29978 ms | ok |
| 8 | Mumbai | nonveg | PASS | 5 | 10681 | 17894 ms | ok |
| 9 | Delhi | jain | FAIL | 1 | 1079 | 9204 ms | AI service error (likely 429) |
| 10 | Hyderabad | veg | PASS | 2 | 3456 | 15054 ms | ok |
| 11 | Pune | veg | PASS | 0 | 977 | 1750 ms | ok |
| 12 | Chennai | nonveg | PASS | 0 | 1085 | 8111 ms | ok |
| 13 | Bengaluru | veg | PASS | 2 | 4995 | 9177 ms | ok |
