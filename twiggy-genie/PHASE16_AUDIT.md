# Operation Titanium — Phase 16 Audit (`PHASE16_AUDIT.md`)

**Backup created:** `twiggy-genie/backups/twiggy_genie_pre_p16_20261227_025729.db` (`1,101,824` bytes).  
**Live DB baseline:** `120` restaurants, `3,000` dishes, `0` users, `0` orders, `6` migrations, `0` FK errors.  
**Opening hours distribution:** `108` restaurants `10:00-23:00` (`9` with `is_open=0`, `99` with `is_open=1`), `12` restaurants `18:00-02:00` (`is_open=1`).

## Honest Classification of Existing Official 40-Intent Evaluator (`run_official_intents.py`)
- Invokes actual Groq LLM? **No**
- Communicates over real `/mcp` Streamable HTTP? **Yes**
- Compares resulting cart/order state against `expect`? **Yes**
- Verifies diet, allergen, budget, high-value, and injection guards? **Yes**
- Measures actual MCP tool calls & latency? **Yes** (`avg_mcp=3.3`, `avg_lat=241.57 ms`)
- Measures LLM tokens / cost? **No** (no LLM invoked)
- **Classification:** **MCP integration evaluation with deterministic orchestration** — **NOT** a full LLM evaluation. Therefore Phase 16 added a separate live-LLM benchmark (`backend/evaluation/run_official_llm_eval.py`).

## Defects Caught & Resolved in Phase 16
1. `enforce_open_hours` defaulted to `False` → changed default to **`True`** in `config.py`, hardened malformed/out-of-range hours to fail closed (`False`), and added injectable `set_clock_for_tests()` in `delivery.py`.
2. **Real consistency bug discovered**: Intent #16 (Hyderabad, Jain) failed once `open_hours` turned ON because MCP `search_restaurants` and `get_menu` returned raw `rest.is_open` instead of checking `is_within_open_hours()`. Fixed both to compute effective `is_open` and expose `open_hours`.
3. Agent search loops (Conv A burned 6 iterations / `7,080` tokens) → capped `search_restaurants` to 2 distinct calls once open candidates exist (reusing cached candidates) + added grounded fallback summary from actual retrieved restaurants.
4. `last_open_search_result` initialized at top of `run_turn_events()` to prevent `UnboundLocalError` on early exceptions.
