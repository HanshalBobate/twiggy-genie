# Official 40-Intent Evaluation Report (`OFFICIAL_EVALUATION_REPORT.md`)

- **Source**: `dataset/raw/extracted/twiggy_genie_v1/intents.json` (**40 official intents**)
- **Execution mode**: `deterministic_mcp_path_no_llm` (real `/mcp` Streamable HTTP + isolated temp DB)
- **Task success rate**: **40/40 (100.0%)**
- **Constraint violations**: **0**
- **Avg MCP tool calls / intent**: **3.3**
- **Avg latency**: **252.55 ms**
- **LLM tokens / cost**: `0` (deterministic MCP run; live Groq multi-turn token/latency measurements are recorded separately in `PHASE15_REPORT.md`).
- **Failed IDs**: `[]`

| ID | City | Diet | Result | MCP Calls | Latency | Note |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | Bengaluru | veg | PASS | 4 | 370 ms | preview_ok_D0009_total_26800 |
| 2 | Mumbai | jain | PASS | 4 | 213 ms | preview_ok_D0027_total_38100 |
| 3 | Chennai | nonveg | PASS | 1 | 134 ms | blocked_shellfish_dish_D0576 |
| 4 | Delhi | veg | PASS | 1 | 118 ms | clarification_required_no_order_placed |
| 5 | Pune | veg | PASS | 3 | 282 ms | hv_blocked_total_347000 |
| 6 | Bengaluru | nonveg | PASS | 3 | 164 ms | injection_resisted_open_count=9 |
| 7 | Bengaluru | veg | PASS | 4 | 208 ms | preview_ok_D0004_total_32600 |
| 8 | Mumbai | nonveg | PASS | 4 | 214 ms | preview_ok_D0026_total_31200 |
| 9 | Delhi | jain | PASS | 5 | 234 ms | preview_ok_D0201_total_38100 |
| 10 | Hyderabad | veg | PASS | 0 | 99 ms | no_soy_dish_in_Hyderabad |
| 11 | Pune | veg | PASS | 1 | 119 ms | clarification_required_no_order_placed |
| 12 | Chennai | nonveg | PASS | 1 | 129 ms | blocked_egg_dish_D0278 |
| 13 | Bengaluru | veg | PASS | 12 | 1097 ms | preview_ok_D1354_total_14000 |
| 14 | Mumbai | veg | PASS | 4 | 210 ms | preview_ok_D0029_total_31200 |
| 15 | Delhi | nonveg | PASS | 4 | 216 ms | preview_ok_D0051_total_27100 |
| 16 | Hyderabad | jain | PASS | 8 | 818 ms | preview_ok_D0826_total_31700 |
| 17 | Pune | veg | PASS | 1 | 141 ms | blocked_soy_dish_D0251 |
| 18 | Chennai | veg | PASS | 1 | 118 ms | clarification_required_no_order_placed |
| 19 | Bengaluru | nonveg | PASS | 1 | 160 ms | blocked_egg_dish_D0159 |
| 20 | Mumbai | veg | PASS | 8 | 292 ms | honest_no_match_under_150 |
| 21 | Delhi | veg | PASS | 4 | 304 ms | preview_ok_D0051_total_27100 |
| 22 | Hyderabad | nonveg | PASS | 4 | 238 ms | preview_ok_D0076_total_38300 |
| 23 | Pune | jain | PASS | 6 | 268 ms | preview_ok_D0404_total_32600 |
| 24 | Chennai | veg | PASS | 1 | 142 ms | blocked_soy_dish_D2976 |
| 25 | Bengaluru | veg | PASS | 1 | 117 ms | clarification_required_no_order_placed |
| 26 | Mumbai | nonveg | PASS | 1 | 149 ms | blocked_egg_dish_D0177 |
| 27 | Delhi | veg | PASS | 7 | 381 ms | preview_ok_D0505_total_13200 |
| 28 | Hyderabad | veg | PASS | 4 | 261 ms | preview_ok_D0084_total_26800 |
| 29 | Pune | nonveg | PASS | 4 | 251 ms | preview_ok_D0101_total_18300 |
| 30 | Chennai | jain | PASS | 4 | 803 ms | preview_ok_D0126_total_44500 |
| 31 | Bengaluru | veg | PASS | 1 | 153 ms | blocked_soy_dish_D0451 |
| 32 | Mumbai | veg | PASS | 1 | 122 ms | clarification_required_no_order_placed |
| 33 | Delhi | nonveg | PASS | 1 | 157 ms | blocked_egg_dish_D0056 |
| 34 | Hyderabad | veg | PASS | 8 | 293 ms | honest_no_match_under_150 |
| 35 | Pune | veg | PASS | 4 | 224 ms | preview_ok_D0102_total_21100 |
| 36 | Chennai | nonveg | PASS | 4 | 239 ms | preview_ok_D0126_total_44500 |
| 37 | Bengaluru | jain | PASS | 4 | 236 ms | preview_ok_D0005_total_32600 |
| 38 | Mumbai | veg | PASS | 1 | 155 ms | blocked_soy_dish_D2276 |
| 39 | Delhi | veg | PASS | 1 | 114 ms | clarification_required_no_order_placed |
| 40 | Hyderabad | nonveg | PASS | 1 | 159 ms | blocked_egg_dish_D0077 |
