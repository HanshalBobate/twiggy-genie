# Operation Titanium — Phase 16 Report (`PHASE16_REPORT.md`)
## Global Evaluator Readiness & Public Release

---

## 1. Priorities Completed

| Priority | Status | Evidence |
| :--- | :---: | :--- |
| **P1 — Opening-hours enforcement ON by default** | **PASS** | `settings.enforce_open_hours = True` ([config.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/config.py)); malformed hours fail closed; live `uvicorn` blocked `R001` at current IST night hour (`HTTP 400`); preview-while-open → close-before-place rejected at **both** REST (`400`) and MCP (`isError=True`); MCP `search_restaurants`/`get_menu` now compute effective `is_open` & expose `open_hours`. |
| **P2 — Official evaluator verification + Live-LLM benchmark** | **PASS** | Classified `run_official_intents.py` honestly as **MCP integration eval with deterministic orchestration** (**40/40, 0 violations, `avg_mcp=3.3`**). Added separate live Groq benchmark [run_official_llm_eval.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_official_llm_eval.py) (**13 unique templates**: **12/13 passed (92.31%)**, **0 violations**, **`avg_calls=1.77`**, **`47,913` tokens**). |
| **P3 — Fix agent search loops** | **PASS** | `search_restaurants` capped at 2 distinct calls once open candidates exist + grounded fallback reply. Intent #1 dropped from **`6` calls / `7,080` tokens (failed max iterations)** → **`1` call / `2,425` tokens (`3,212 ms`, `PASS`)**! |
| **P4 — Final adversarial tests** | **PASS** | [test_phase16_readiness.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/tests/test_phase16_readiness.py) verified all opening-hours boundaries, overnight `18:00-02:00`, malformed hours, preview-then-close on REST & MCP, search-loop cap + fallback, confirmation matrix, allergen injection, and stale preview `409`. |
| **P5 — Repository release checklist** | **PASS** | Updated [REPOSITORY_RELEASE_CHECKLIST.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/REPOSITORY_RELEASE_CHECKLIST.md) (`PRIVATE`, `73` uncommitted, `0` secrets, exact commands). No push / no visibility change. |
| **P6 — Remote deployment plan** | **PASS** | Created [REMOTE_DEPLOYMENT_PLAN.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/REMOTE_DEPLOYMENT_PLAN.md) comparing Railway, Render, Fly.io, and VPS with persistent SQLite disk requirements. No deployment performed. |
| **P7 — Judge walkthrough prep** | **PASS** | Updated [JUDGE_WALKTHROUGH_PREPARATION.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/JUDGE_WALKTHROUGH_PREPARATION.md) covering all 10 requested topics + real evaluation failures & fixes. |

---

## 2. Final Verification Results

| Suite | Status | Exact Result |
| :--- | :---: | :--- |
| Full Backend `pytest tests -q` | **PASS** | **`129 passed, 0 failed`** (`16` Starlette 422 warnings, `24.18s`) |
| Post-fix targeted pytest (`test_phase16_readiness.py`, `test_mcp.py`, `test_phase15_fixes.py`) | **PASS** | **`11 passed, 0 failed`** (`3.77s`) |
| 32-Scenario Deterministic Eval | **PASS** | **`32/32 passed (100.0%)`** |
| Official 40-Intent Deterministic MCP Eval | **PASS** | **`40/40 passed (100.0%)`**, `0` violations, `avg_mcp=3.3`, `avg_lat=241.57 ms` |
| Official Live-LLM Benchmark (13 unique templates, Groq `openai/gpt-oss-120b`) | **12/13 (92.31%)** | `0` violations, `0` `429` crashes, `avg_calls=1.77`, `47,913` tokens (`42,211` prompt / `5,702` completion), avg `10,415.54 ms`. Intent #9 failed due to upstream Groq `400 tool_use_failed` malformed JSON quote typo (`"limit":10"`). |
| External HTTP MCP 26-Scenario Eval *(test-only `ENFORCE_OPEN_HOURS=false` at 3 AM IST)* | **PASS** | **`26/26 passed (100.0%)`**, avg `88.31 ms` |
| Default Production Open-Hours Check (live `uvicorn`, 3 AM IST) | **PASS** | Blocked `R001` (`10:00-23:00`) with HTTP **`400`** |
| Live DB Integrity | **PASS** | Backed up (`twiggy_genie_pre_p16_20261227_025729.db`); `120` restaurants, `3,000` dishes, `0` users/orders, `6` migrations, `0` FK errors |

> **Honest note on Intent #9 in `OFFICIAL_LLM_EVALUATION_REPORT.md`:** The script's generic error label printed `"AI service error (likely 429)"`, while the actual traceback in `task-1020.log` shows `groq.BadRequestError: 400 tool_use_failed` (upstream model malformed JSON `"limit":10"`).

---

## 3. Manual Actions Remaining (Per Restrictions)
1. Push final commits and flip `HanshalBobate/twiggy-genie` from **`PRIVATE`** to **`PUBLIC`** (`REPOSITORY_RELEASE_CHECKLIST.md`).
2. Deploy backend with persistent disk behind public HTTPS (`REMOTE_DEPLOYMENT_PLAN.md`) so the remote hidden evaluator can reach `/mcp` and `/api/eval/token`.
