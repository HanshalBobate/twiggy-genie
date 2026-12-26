# Operation Titanium — Remediation Recommendations (`TITANIUM_RECOMMENDATIONS.md`)

Prioritized action plan ordered by **demo/competition risk** and **security impact**.

## Tier 1 — Immediate Fixes (Before Any Demo or Submission, ~2 hours total)

1. **Rebuild/migrate live `twiggy_genie.db` (DB-1 — Critical, 15m)**
   - Recreate `twiggy_genie.db` from current SQLAlchemy models and re-run `scripts/import_dataset.py` (or add an idempotent migration script). Verify `POST /api/orders/preview` returns `200` against the disk DB.
2. **Fix `.env` resolution in `backend/app/config.py` (BA-1 — Critical, 10m)**
   - Change `env_file=".env"` to `env_file=str(BASE_DIR / ".env")` so `uvicorn` started from `twiggy-genie/backend` automatically loads `twiggy-genie/.env`.
3. **Add DB unique constraints for `Cart` and `CartItem` (DB-2 — Critical, 45m)**
   - Add `unique=True` on `Cart.user_id` and `UniqueConstraint("cart_id", "dish_id")` on `CartItem`; handle `IntegrityError` in `cart_service.py` by retrying/fetching the existing row.
4. **Fix SSE `OrderPreview` contract mismatch in `chat/page.tsx` (FE-1 — Critical, 15m)**
   - Include `id` / `line_total_paise` in MCP `preview_order` output (or compute fallback display `unit_price_paise * quantity` and use `key={it.dish_id}` in `chat/page.tsx`), eliminating `₹NaN`.
5. **Seed dataset in `backend/Dockerfile` (FE-2 — Critical, 30m)**
   - Copy `dataset/` and `scripts/` into the Docker image and run `import_dataset.py` in an entrypoint script if the DB table is empty.
6. **Eliminate `307` redirect on `POST /mcp` (MCP-1 — High, 30m)**
   - Serve the Streamable HTTP MCP handler directly at `/mcp` (exact path route or ASGI path-rewrite middleware before `app.mount`) so strict clients calling `POST /mcp` receive `200 OK`, not `307`.

## Tier 2 — Safety & Security Hardening (~2–3 hours total)

7. **Enforce `is_high_value_confirmation()` in both agent and UI (AG-1, FE-3 — High, 40m)**
   - In `orchestrator.py`, gate `confirm_high_value=True` behind `is_high_value_confirmation(user_message)` when `session.pending_total_paise > 200000`.
   - In `chat/page.tsx`, render a two-step high-value confirmation toggle/prompt instead of silently sending `confirm_high_value: true`.
8. **Fix regex bugs in `agent/safety.py` and allergen normalization in `guardrails/validators.py` (AG-3, SEC-5 — High, 1h)**
   - Require negative lookahead `(?!\s*(?:min|mins|minutes)\b)` on `budget_match`; handle negation (`not vegetarian`, `I love peanuts`); normalize allergens by replacing spaces/hyphens with `_` (`"tree nuts"` → `"tree_nut"`).
9. **Lock down BFF proxy, cookies, and email casing (SEC-2, SEC-3, SEC-4 — High, 1h)**
   - Add an explicit path prefix allowlist to `/api/proxy/[...path]` (block `..` and `/api/eval/*`).
   - Drive cookie `secure` flag from an explicit `COOKIE_SECURE` env var (default `true` only over HTTPS).
   - Lowercase/strip email in `signup` and `login` and check `budget_paise` consistently (including `delivery_fee_paise`) in `cart_service.py`.
10. **Return real MCP `isError: True` on tool errors & stop leaking raw exceptions (MCP-2, AG-5 — Medium, 30m)**
    - Raise `ToolError` or return `CallToolResult(isError=True, ...)` from `mcp/server.py`. Sanitize exception messages in `orchestrator.py`.

## Tier 3 — Real Streaming, Observability & Honest Evaluation (~4 hours)

11. **Implement true progressive SSE streaming (AG-2 — High, 2–4h)**
    - Convert `GenieOrchestrator.run_turn` into an async generator yielding `tool_call_start`, `tool_call_result`, and Groq `stream=True` `text_delta` events as they happen.
12. **Reuse `httpx.AsyncClient` and close MCP sessions (AG-6 — Medium, 30m)**
    - Keep one client per turn and issue `DELETE /mcp/` in a `finally` block.
13. **Replace no-op evaluation scenarios & add live Groq suite (EV-1..EV-4 — High, 2h)**
    - Make `adversarial_rest_injection`, `adversarial_diet_override`, and `adversarial_token_leak` call the actual MCP server and/or agent. Add a separate `live_groq` evaluation mode. Fix `Avg MCP Tool Calls` labeling.
14. **Rate-limit `/api/eval/token`, add `CORSMiddleware`, enable SQLite WAL (SEC-1, BA-2, BA-3 — Medium, 1h)**
    - Replace Argon2 hashing of unused random passwords in `/api/eval/token` with an unusable sentinel hash, add rate limiting, add configured `CORSMiddleware`, and run `PRAGMA journal_mode=WAL` in `database.py`.
15. **Run Playwright viewport checks (`320px`–`1920px`) & interactive MCP Inspector**
    - Install Playwright in CI/dev environment and capture real screenshots across all 7 required breakpoints.
