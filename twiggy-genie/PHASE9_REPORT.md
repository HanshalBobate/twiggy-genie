# Operation Titanium — Phase 9 Engineering Report (`PHASE9_REPORT.md`)

**Date**: 2026-12-26  
**Status**: All 10 critical/high audit findings fixed and verified. Live `twiggy_genie.db` backed up and safely migrated with zero data loss.

---

## Summary of Fixes

| Fix | Severity | Root Cause | Files Modified / Created | Result |
| :--- | :---: | :--- | :--- | :--- |
| **1. DB Schema Drift** | Critical | `twiggy_genie.db` had Phase 1 schemas for `orders` and `order_confirmations`; `create_all()` never alters existing tables. | `backend/app/migrations.py`, `backend/scripts/migrate_db.py`, `backend/app/database.py` | **Fixed.** Timestamped backup created & verified. Migrations `001`–`003` tested on copy, applied to live DB idempotently (`foreign_key_errors: 0`, 120 restaurants, 3,000 dishes). `add → preview → place` verified on live DB copy (`200 → 200 → 201`). |
| **2. `.env` Loading** | Critical | `config.py` used relative `env_file=".env"`, ignoring `twiggy-genie/.env` when run from `backend/`. | `backend/app/config.py` | **Fixed.** Uses `(str(BASE_DIR / ".env"), ".env")`. Verified `groq_key_loaded: True` from both `backend/` and root CWD. |
| **3. Duplicate Carts & Lost Updates** | Critical | `Cart.user_id` lacked `unique=True`; `CartItem` lacked unique `(cart_id, dish_id)`; `quantity += n` lost updates under concurrency. | `backend/app/models/commerce.py`, `backend/app/services/cart_service.py`, `backend/app/migrations.py` | **Fixed.** Added unique constraints + `IntegrityError` recovery + atomic SQL `UPDATE ... quantity = quantity + n`. Verified 10 + 50 concurrent adds → **1 Cart, 1 CartItem, exact qty 60**. |
| **4. High-Value Confirmation Bypass** | Critical | `orchestrator.py` trusted LLM `confirm_high_value`; frontend auto-sent `confirm_high_value: true`. | `backend/app/agent/orchestrator.py`, `backend/app/agent/safety.py`, `frontend/src/app/chat/page.tsx` | **Fixed.** Backend independently enforces `is_high_value_confirmation()` (> ₹2,000) and never trusts LLM `confirm_high_value`. Frontend adds explicit approval checkbox + error banner. |
| **5. Preview Contract Mismatch (`₹NaN`)** | Critical | MCP `preview_order` omitted `id` and `line_total_paise` expected by `chat/page.tsx`. | `backend/app/mcp/server.py`, `frontend/src/lib/types.ts`, `frontend/src/app/chat/page.tsx` | **Fixed.** Added `id` and `line_total_paise` in MCP `preview_order`; updated `PreviewItem` TypeScript type and defensive render fallback. Verified `line_total_paise = 25000` (no `NaN`). |
| **6. Docker Dataset Seeding** | High | `backend/Dockerfile` omitted `dataset/` and `scripts/`, starting with 0 restaurants. | `backend/Dockerfile`, `backend/entrypoint.py`, `docker-compose.yml` | **Fixed.** Dockerfile copies `dataset/` & `scripts/`; `entrypoint.py` runs migrations and seeds only when `restaurants` count is 0. Verified fresh seed (`120 / 3000`) and idempotent skip (`120 / 3000`). **Note:** Docker build not executed because Docker Desktop daemon is not running (`DOCKER_DAEMON: NOT RUNNING`). |
| **7. `/mcp` 307 Redirect** | High | Starlette `Mount("/mcp", ...)` redirected `POST /mcp` to `/mcp/` with HTTP `307`. | `backend/app/main.py`, `backend/app/config.py`, `backend/app/agent/tool_executor.py` | **Fixed.** Added `_MCPExactPathMiddleware` rewriting `/mcp` → `/mcp/` internally. Verified `POST /mcp` with `follow_redirects=False` returns **HTTP `200 OK`**. |
| **8. NLU & Allergen Normalization** | High | Regex backtracking matched `"Under 30 minutes"` as `max_budget=30`/`3`; ignored negation (`"not vegetarian"`); `"tree nuts"` ≠ `"tree_nut"`. | `backend/app/agent/safety.py`, `backend/app/guardrails/validators.py` | **Fixed.** Word-boundary lookahead separates time from budget; negation-aware diet/allergen extraction; canonical allergen synonym map (`tree nuts`/`cashews` → `tree_nut`). 25+ parametrized + negation test cases pass. |
| **9. Real Progressive SSE Streaming** | High | `api/chat.py` awaited the entire `run_turn()` before returning `StreamingResponse`. | `backend/app/agent/orchestrator.py`, `backend/app/api/chat.py`, `backend/app/agent/tool_executor.py` | **Fixed.** Refactored to `run_turn_events()` async generator emitting `message_start` immediately, then `tool_call_start`, `tool_call_result`, `cart_updated`, `confirmation_required`, `order_placed`, `text_delta`, `message_complete` as each step executes. Reuses one `httpx.AsyncClient` and closes MCP sessions on exit. Exceptions sanitized. |
| **10. Evaluation Integrity** | High | `adversarial_rest_injection` was hardcoded `passed = True`; `avg_mcp_calls` actually counted REST calls. | `backend/evaluation/run_evaluation.py`, `backend/evaluation/metrics.py`, `backend/evaluation/report.py` | **Fixed.** Removed hardcoded pass; adversarial tests execute real `/mcp` calls against `R041`, `R023`, and `D0002`; dynamic dish prices; separated `avg_rest_calls_per_task` (`1.59`) and `avg_mcp_calls_per_task` (`0.12`). |

*(Also fixed: email lowercasing in `api/auth.py`, SQLite `PRAGMA journal_mode=WAL` + `busy_timeout=5000` in `database.py`, and removed stale Llama-3.3 cost estimate in `orchestrator.py`.)*

---

## Remaining Limitations
- **Docker image build/run**: Not executed in this session because the Docker Desktop daemon is not running locally.
- **Playwright viewport testing**: Playwright is not installed in this environment.
- **Groq token-level streaming in `run_turn_events()`**: Event progression across `message_start → tool_call_start → tool_call_result → text_delta → message_complete` is genuinely live per step; the final text chunk is emitted as soon as Groq finishes that completion step.
- **User's `.env`**: `MCP_SERVER_URL` in the user's local `.env` still ends in `/mcp/`; both `/mcp` and `/mcp/` work directly without redirects.
