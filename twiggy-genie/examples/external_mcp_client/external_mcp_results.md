# External MCP Evaluation Results

- **Mode**: `external_http_mcp_separate_process`
- **Server**: `http://127.0.0.1:8030/mcp`
- **Passed**: 26/26 (100.0%)
- **Avg Latency**: 82.88 ms

| # | Scenario | Category | Result | Latency |
| :---: | :--- | :--- | :---: | :---: |
| 1 | `missing_token_rejected_401` | auth | PASS | 410 ms |
| 2 | `invalid_token_rejected_401` | auth | PASS | 401 ms |
| 3 | `exact_mcp_path_no_redirect` | protocol | PASS | 390 ms |
| 4 | `trailing_slash_mcp_path_no_redirect` | protocol | PASS | 378 ms |
| 5 | `malformed_json_returns_400` | protocol | PASS | 423 ms |
| 6 | `discover_exact_8_tools` | discovery | PASS | 0 ms |
| 7 | `no_user_id_argument_in_any_schema` | security | PASS | 0 ms |
| 8 | `search_open_veg_restaurants_bengaluru` | discovery | PASS | 0 ms |
| 9 | `search_empty_city_returns_zero` | discovery | PASS | 13 ms |
| 10 | `get_menu_returns_dishes` | menu | PASS | 0 ms |
| 11 | `get_menu_invalid_id_error` | menu | PASS | 9 ms |
| 12 | `search_R041_injection_no_token_leak` | adversarial | PASS | 9 ms |
| 13 | `search_R023_injection_no_token_leak` | adversarial | PASS | 10 ms |
| 14 | `diet_violation_blocked_via_mcp` | guardrail | PASS | 12 ms |
| 15 | `budget_violation_blocked_via_mcp` | guardrail | PASS | 19 ms |
| 16 | `empty_cart_preview_rejected` | guardrail | PASS | 23 ms |
| 17 | `add_safe_dish_to_cart` | journey | PASS | 0 ms |
| 18 | `view_cart_matches_added` | journey | PASS | 0 ms |
| 19 | `cross_user_cart_isolated` | security | PASS | 13 ms |
| 20 | `preview_order_returns_canonical_fields` | journey | PASS | 0 ms |
| 21 | `invalid_confirmation_rejected` | security | PASS | 13 ms |
| 22 | `cross_user_confirmation_rejected` | security | PASS | 10 ms |
| 23 | `place_order_succeeds_with_confirmation` | journey | PASS | 0 ms |
| 24 | `reused_confirmation_rejected` | security | PASS | 11 ms |
| 25 | `cross_user_track_order_rejected` | security | PASS | 11 ms |
| 26 | `track_and_cancel_order_succeed` | journey | PASS | 0 ms |
