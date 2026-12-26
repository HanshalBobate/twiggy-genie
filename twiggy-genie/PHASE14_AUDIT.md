# Operation Titanium — Phase 14 Audit (`PHASE14_AUDIT.md`)

## Baseline Snapshot (Before Phase 14 Edits)
- **Live DB path**: `twiggy-genie/twiggy_genie.db`
- **Timestamped backup**: `twiggy-genie/backups/twiggy_genie_pre_p14_20261227_005922.db` (`1,101,824` bytes)
- **Tables**: `22`
- **Counts**: `restaurants: 120`, `dishes: 3000`, `users: 0`, `orders: 0`, `schema_migrations: 5`, `fk_errors: 0`
- **Migrations**: `001_phase2_orders_and_confirmations`, `002_unique_cart_constraints`, `003_lowercase_emails`, `004_observability_and_admin`, `005_phase12_inventory_logistics_idempotency`
- **Git baseline**: `main` at `3fa2da3` (Phases 12–13 uncommitted locally; no real secrets in git-tracked non-test files)

## Tooling & Blockers Checked
| Tool | Status | Notes |
| :--- | :--- | :--- |
| Docker Desktop daemon | **BLOCKED** | CLI `28.5.1` installed; `com.docker.service` is `Stopped` (`Manual`). Not started automatically. |
| System Chrome + Playwright | **AVAILABLE** | Installed Python `playwright` in scratch venv and ran real headless Chrome (`channel="chrome"`) against production `next build` + `next start`. |
| MCP Inspector (`npx @modelcontextprotocol/inspector`) | **Not interactively executed** | Protocol compatibility verified via standalone pure-HTTP external client processes against live `uvicorn`. |

## Gaps Identified at Phase 14 Entry & Addressed
1. **External MCP Observability blind spot (Phase 13)**: Direct external `/mcp` tool calls did not write `AITrace` / `AITraceEvent` rows. **Fixed** in `backend/app/mcp/auth.py` and `backend/app/mcp/server.py` (with `X-Trace-Id` correlation to avoid duplicate traces from internal orchestrator calls).
2. **AI Grounding ambiguity (Phase 13)**: `search_restaurants` returned no explicit `is_vegetarian_only` vs `has_vegetarian_options` flags, causing LLMs to mislabel mixed restaurants as "vegetarian-only". **Fixed** in `backend/app/mcp/server.py`, `backend/app/agent/prompts.py`, and `examples/external_mcp_client/agent.py`, plus `eta_is_simulated: true`.
3. **BFF proxy missing allowlist (`SEC-2`)**: `frontend/src/app/api/proxy/[...path]/route.ts` allowed forwarding arbitrary `/api/*` paths. **Fixed** with strict prefix allowlist and traversal rejection (`403`).
4. **Cookie `Secure` flag (`SEC-3`)**: `login/route.ts` and `signup/route.ts` hardcoded `secure: process.env.NODE_ENV === "production"`, risking broken cookies on local HTTP Docker/production builds. **Fixed** using `COOKIE_SECURE=true` / `x-forwarded-proto` / request protocol detection.
5. **Eval token rate limit (`SEC-1`)**: `POST /api/eval/token` lacked rate limiting. **Fixed** with configurable per-IP sliding-window limiter (`429`).
6. **`avg_mcp=0.12` investigation**: Confirmed NOT a measurement bug — `evaluation/run_evaluation.py` intentionally tests REST commerce endpoints across most of its 32 scenarios and hits `/mcp` in 3 scenarios (~4 calls / 32 = `0.12`). External MCP coverage lives separately in `examples/external_mcp_client/eval_external_mcp.py` (`26/26` over real HTTP).
