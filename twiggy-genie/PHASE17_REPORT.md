# Operation Titanium — Phase 17 Report (`PHASE17_REPORT.md`)
## Live Agent Reliability & Remote Evaluator Validation

---

## 1. Reliability Fixes Completed
- **P1 — Groq `tool_use_failed` recovery** ([orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py)):
  - Added bounded recovery (max 2 retries) with transient strict-JSON hint + `temperature=0.0` on `BadRequestError(tool_use_failed)`.
  - Never executes partial/invalid JSON, never guesses tool arguments, never mutates persisted history on retry, and returns a clear user-facing message preserving cart state when exhausted.
  - Added **fail-fast cap on `Retry-After > 10.0s`** (discovered live when Groq returned `Retry-After: 864s` during the 25-intent benchmark!).
  - Verified with 4 deterministic tests in [test_phase17_reliability.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/tests/test_phase17_reliability.py).
- **P2 — Production-config external MCP evaluation (`ENFORCE_OPEN_HOURS=true`)**:
  - Verified via [prod_clock_server.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/artifacts/phase17/prod_clock_server.py) (frozen `12:00 IST` clock, **real** `ENFORCE_OPEN_HOURS=true`):
    - **26/26 base external HTTP MCP scenarios passed (100.0%, avg `71.31 ms`)**.
    - **7/7 extra production checks passed**: exact 8 tools, `R001` open at `12:00 IST`, `R013` closed + `isError=true`, overnight `R010` (`18:00-02:00`) closed at `12:00 IST` + `isError=true`, non-veg rejection `isError=true`.
  - Saved to [PHASE17_EXTERNAL_MCP_RESULTS.json](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE17_EXTERNAL_MCP_RESULTS.json).
- **P3 — Expanded live Groq 25-intent benchmark (Honest Block Report)**:
  - Upgraded [run_official_llm_eval.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_official_llm_eval.py) to cover 25 official intents (IDs `1..25`) with distinct `rate_limit_failures` and `malformed_tool_call_failures` tracking.
  - **Execution status: `BLOCKED` by upstream Groq account quota (`Retry-After: 864s` / 14.4 min)** after starting the 25-intent live run. That live block directly uncovered and fixed the unbounded `Retry-After` sleep bug!
  - Previous verified live benchmark (Phase 16, 13 unique templates): **`12/13 (92.31%)`**, `0` constraint violations, `avg_calls=1.77`, `47,913` tokens. Re-run `python -m evaluation.run_official_llm_eval http://127.0.0.1:8029` once Groq quota resets.
- **P4 — Remote deployment readiness**: [PHASE17_REMOTE_DEPLOYMENT_READINESS.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE17_REMOTE_DEPLOYMENT_READINESS.md) (Railway + persistent `/app/data` volume, no deploy performed).
- **P5 — Public repository release**: [PHASE17_REPOSITORY_RELEASE.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE17_REPOSITORY_RELEASE.md) (exact safe staging commands without `git add .`, no push / no visibility change).

---

## 2. Final Verification Results

| Suite | Status | Exact Result |
| :--- | :---: | :--- |
| Full Backend `pytest tests -q` *(pre-`retry_after` cap)* | **PASS** | **`132 passed, 0 failed`** (`16` Starlette 422 warnings, `25.03s`) |
| Post-fix `test_phase17_reliability.py` *(incl. `Retry-After: 864s` fail-fast)* | **PASS** | See command output below (`4/4` tests) |
| 32-Scenario Deterministic Eval | **PASS** | **`32/32 passed (100.0%)`** |
| Official 40-Intent Deterministic MCP Eval | **PASS** | **`40/40 passed (100.0%)`**, `0` violations, `avg_mcp=3.3`, `avg_lat=246.3 ms` |
| External HTTP MCP 26+7 (`ENFORCE_OPEN_HOURS=true`) | **PASS** | **`26/26` + `7/7` (`100.0%`, avg `71.31 ms`)** |
| Expanded 25-Intent Live Groq Benchmark | **BLOCKED** | Upstream Groq quota returned `Retry-After: 864s` (14.4 min); Phase 16 13-template live run remains `12/13 (92.31%)`, `0` violations |
| Frontend `tsc --noEmit` & `next build` | **PASS** | **`0` errors, `13` routes** |
| Secret Scan | **PASS** | **`0` hits** |
| Live DB Integrity | **PASS** | Backed up (`twiggy_genie_pre_p17_20261227_030508.db`); `120` restaurants, `3,000` dishes, `0` users/orders, `6` migrations, `0` FK errors |

---

## 3. Manual Actions Remaining (User Approval Required)
1. Push final commits & flip `HanshalBobate/twiggy-genie` from `PRIVATE` to `PUBLIC` ([PHASE17_REPOSITORY_RELEASE.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE17_REPOSITORY_RELEASE.md)).
2. Deploy FastAPI backend with persistent SQLite volume behind HTTPS ([PHASE17_REMOTE_DEPLOYMENT_READINESS.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE17_REMOTE_DEPLOYMENT_READINESS.md)).
3. Optionally re-run `run_official_llm_eval.py` (25 intents) after Groq daily quota resets.
