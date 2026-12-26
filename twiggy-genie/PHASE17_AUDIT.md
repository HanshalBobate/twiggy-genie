# Operation Titanium — Phase 17 Audit (`PHASE17_AUDIT.md`)

**Backup created:** `twiggy-genie/backups/twiggy_genie_pre_p17_20261227_030508.db` (`1,101,824` bytes).

## Findings Addressed in Phase 17
1. **Groq `HTTP 400 tool_use_failed` (Intent #9 in Phase 16)**: Upstream model emitted malformed tool-call JSON (`"limit":10"`). No retry existed for `tool_use_failed`. **Fixed** with bounded retry (max 2) + strict JSON corrective system hint + `temperature=0.0` (never mutates DB history, never guesses or executes malformed args).
2. **Groq `Retry-After` unbounded sleep (discovered live in Phase 17!)**: During the expanded 25-intent live run, Groq hit its daily/extended quota and returned **`Retry-After: 864`** (14.4 minutes!). `_call_groq_with_retry()` previously slept blindly for `864.0s`. **Fixed** to fail fast whenever `Retry-After > 10.0s`, returning a clean rate-limit message while preserving cart & conversation.
3. **Production-config external MCP proof**: Phase 16 external MCP eval ran with `ENFORCE_OPEN_HOURS=false`. Phase 17 added `artifacts/phase17/prod_clock_server.py` running **`ENFORCE_OPEN_HOURS=true`** with a frozen daytime IST clock (`12:00 IST`) — zero weakening of production enforcement!
4. **Honest live-LLM error labeling**: Updated `backend/evaluation/run_official_llm_eval.py` to count `rate_limit_failures` and `malformed_tool_call_failures` distinctly instead of labeling errors `"likely 429"`.
