# Phase 14 Security & Configuration Audit (`PHASE14_SECURITY_AUDIT.md`)

## Findings & Resolution Summary

| ID | Severity | Finding | Status | Evidence / Fix |
| :--- | :---: | :--- | :---: | :--- |
| SEC-1 | **High** | Unauthenticated `POST /api/eval/token` lacked rate limiting | **FIXED** | Added per-IP sliding-window limiter in `backend/app/api/eval.py` (`settings.eval_token_rate_limit_per_minute`, default `120/min`); verified `429` in `test_eval_token_rate_limiting`. |
| SEC-2 | **High** | BFF proxy `/api/proxy/[...path]` had no path allowlist | **FIXED** | Added strict `ALLOWED_PREFIXES` + traversal blocking in `frontend/src/app/api/proxy/[...path]/route.ts`; verified `403` on `/api/proxy/eval/token` during live browser QA. |
| SEC-3 | **High** | Auth cookie `secure` hardcoded to `NODE_ENV === "production"` | **FIXED** | Updated `login/route.ts` & `signup/route.ts` to use `COOKIE_SECURE === "true"` or HTTPS request/proxy proto; verified real login + session refresh over HTTP prod build. |
| OBS-1 | **Medium** | Direct external MCP calls unobservable (including `401` attempts) | **FIXED** | Instrumented `mcp/auth.py` & `mcp/server.py` with fail-safe `TraceCollector` logging; verified zero raw token leakage in `test_external_mcp_observability_success_failure_auth_and_sanitization`. |
| AG-5 | **Medium** | `search_restaurants` lacked `is_vegetarian_only` vs `has_vegetarian_options` | **FIXED** | Computed both flags from actual `Dish.veg_type` counts and added `eta_is_simulated: true` + stricter grounding rules in `prompts.py` and `examples/external_mcp_client/agent.py`. |
| CFG-1 | **Low** | No `CORSMiddleware` configured on FastAPI | **Accepted / Informational** | Next.js uses same-origin BFF proxy (`/api/proxy/*`), so browser CORS is not required; external MCP clients use server-to-server HTTP. Documented as intentional default-deny CORS. |
| CFG-2 | **Low** | `config.py` default `secret_key` placeholder & `debug=True` | **Documented** | `docker-compose.yml` explicitly sets `DEBUG=false` and `APP_ENV=production`. Operators must set a strong `SECRET_KEY` in production `.env`. |
| DEP-1 | **Informational** | Dependency & secret hygiene scan | **PASS** | `npm audit --audit-level=moderate`: **0 vulnerabilities**. `pip check`: **No broken requirements found**. `git grep` secret scan on tracked non-test files: **0 hits**. |

## Verified Security Controls
- **No default admin account**: Admin access requires explicit CLI promotion (`backend/scripts/promote_admin.py`).
- **RBAC verified**: Non-admin user receives `403` on `/api/admin/observability/overview` and `/api/admin/operations/*`.
- **Cross-user isolation verified**: Cart, order, preview confirmation, and order tracking reject cross-user access (`404`/`error`).
- **Password hashing**: Argon2id via `argon2-cffi`.
- **Token storage**: Random 256-bit tokens (`secrets.token_urlsafe(32)`), SHA-256 hashed in `auth_tokens`, `HttpOnly` + `SameSite=Lax` cookies in BFF.
- **High-value & confirmation enforcement**: Orders > `₹2,000` (`200000` paise) blocked server-side without explicit consent (`10/10` concurrent requests blocked with `422`).
- **Inventory & cancellation safety**: `cancel_order` checks `CANCELLABLE_STATES` before calling `release_stock_atomic`, preventing stock release after fulfillment.
- **SQL injection safety**: All queries use SQLAlchemy 2.0 ORM bound parameters.
