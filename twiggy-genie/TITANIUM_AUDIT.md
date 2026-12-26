# Operation Titanium — Deep Engineering Audit (`TITANIUM_AUDIT.md`)

**Date**: 2026-12-26  
**Scope**: Full-stack technical audit of Twiggy Genie (Phases 1–7). No production logic was modified during this audit. All findings are grounded in direct source inspection and empirical probes run against isolated temporary copies of the database.

---

## Executive Summary

Twiggy Genie has a clean modular layout, solid password/token hashing (Argon2 + SHA-256), real atomic `OrderConfirmation` claiming under concurrent `place_order` (`1 × 201, 9 × 409`), zero `npm audit` vulnerabilities, zero broken Python requirements, and verified live Groq `openai/gpt-oss-120b` tool-calling and `R041` prompt-injection resistance.

However, the audit uncovered **4 Critical** and **8 High** severity defects that will break live demos, external MCP clients, Docker deployments, or safety guarantees if left unfixed:
- Live `twiggy_genie.db` has **Phase 1 schema drift** and crashes with **HTTP 500** on `POST /api/orders/preview`.
- `config.py` loads `.env` from CWD (`backend/.env`), **silently ignoring** `twiggy-genie/.env` when launched from `backend/`.
- `POST /mcp` returns **HTTP 307** to `/mcp/`, breaking strict Streamable HTTP MCP clients.
- Concurrent `add_to_cart` creates **8 duplicate `Cart` and `CartItem` rows** for a single user.
- Frontend `chat/page.tsx` renders **`₹NaN`** on SSE order previews and auto-sets `confirm_high_value: true`.
- `backend/evaluation/run_evaluation.py` contains a hardcoded no-op (`passed = True`) for `adversarial_rest_injection`.

---

## Audit 1 — Backend Architecture

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| BA-1 | **Critical** | [config.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/config.py#L30-L34) | `env_file=".env"` resolves relative to CWD (`twiggy-genie/backend`), not `BASE_DIR` (`twiggy-genie/`). Running `uvicorn app.main:app` from `backend/` produced `settings.groq_api_key loaded from CWD .env: False` even though `twiggy-genie/.env` exists. |
| BA-2 | **High** | [main.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/main.py#L33-L51) | No `CORSMiddleware` configured. `OPTIONS /api/restaurants` with `Origin: http://localhost:3000` returned `405 Method Not Allowed` with `Access-Control-Allow-Origin: None`. Also no global exception handler. |
| BA-3 | **Medium** | [database.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/database.py#L20-L25) | SQLite runs in `journal_mode=delete` (not `WAL`). `busy_timeout=5000` is SQLite default, but write contention under concurrent multi-worker requests is higher without `PRAGMA journal_mode=WAL`. |
| BA-4 | **Medium** | [commerce.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/commerce.py#L60-L89) | `GET /api/restaurants` loads all matching rows into Python memory (`db.scalars(stmt).all()`), computes ETA with `prep_minutes=None` (ignoring real dish prep times, always returning `15 + 15 = 30`), and slices in Python instead of SQL pagination. `GET /api/restaurants/{id}` returns `delivery_estimate: None`. |
| BA-5 | **Medium** | [auth/dependencies.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/auth/dependencies.py#L15-L52), [mcp/auth.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/mcp/auth.py#L16-L33) | Duplicate token-resolution logic between FastAPI dependency and MCP middleware. Also `mcp/server.py` duplicates restaurant-filtering SQL from `api/commerce.py`. |
| BA-6 | **Low** | [orders.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/orders.py#L81-L91) | `GET /api/orders` and `GET /api/chat/sessions` have no pagination (`limit`/`offset`). `GET /api/cart` performs a write side effect (`get_or_create_cart` commits a new `Cart` row on read). |
| BA-7 | **Low** | [validators.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/guardrails/validators.py), [order_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/order_service.py) | Deprecated Starlette constant `HTTP_422_UNPROCESSABLE_ENTITY` emits deprecation warnings in pytest/runtime; should use `HTTP_422_UNPROCESSABLE_CONTENT`. |
| BA-8 | **Low** | [cart.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/cart.py#L1) | Unused imports (`func` in `api/commerce.py` used; `is_high_value_confirmation` in `agent/safety.py` is dead code). |

---

## Audit 2 — Database and Commerce Integrity

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| DB-1 | **Critical** | `twiggy_genie.db` vs [commerce.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/models/commerce.py#L54-L135) | **Schema drift breaks checkout on the live database.** `twiggy_genie.db` still has Phase 1 columns: `orders` lacks `subtotal_paise`, `delivery_fee_paise`, `estimated_delivery_minutes`, `cancelled_at`, `cancellation_reason`; `order_confirmations` only has `['id', 'order_id', 'confirmation_code', 'confirmed_at']`. Empirical probe: `POST /api/orders/preview` returned **HTTP 500** (`sqlite3.OperationalError: table order_confirmations has no column named user_id`). Tests missed this because they use fresh temp DBs. |
| DB-2 | **Critical** | [models/commerce.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/models/commerce.py#L12-L46), [cart_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/cart_service.py#L11-L72) | `Cart.user_id` lacks `unique=True` and `CartItem` lacks `UniqueConstraint("cart_id", "dish_id")`. Empirical probe: 8 concurrent `POST /api/cart/items` calls for a fresh user all returned `200 OK` and created **8 separate `Cart` rows** and **8 separate `CartItem` rows** for one user. |
| DB-3 | **High** | [cart_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/cart_service.py#L58-L62) vs [order_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/order_service.py#L73-L79) | Budget validation is inconsistent: `add_item_to_cart` checks `projected_subtotal` (excluding ₹40 delivery fee), while `preview_order`/`place_order` check `subtotal + delivery_fee_paise`. Empirical probe with ₹350 budget: adding `D0001` (₹343) returned `200`, then `preview_order` failed `422` (`38300 > 35000`). |
| DB-4 | **Medium** | [cart_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/cart_service.py#L75-L100) | `update_cart_item` (`PATCH /api/cart/items/{id}`) does not recheck `restaurant.is_open` or dish availability/diet/allergens. A user can increase quantity after a restaurant closes. |
| DB-5 | **Low** | [models/restaurant.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/models/restaurant.py#L36-L56) | **Inventory behavior**: `Dish` has no `stock`, `inventory_count`, or `is_available` column. No inventory is reserved or decremented on order placement; dish availability is derived solely from `restaurant.is_open`. |
| PASS | — | [order_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/order_service.py#L180-L194) | **Concurrent `place_order` verified safe**: 10 concurrent threads with the same `confirmation_id` yielded `[409, 201, 409×8]` and created **exactly 1 `Order` row**. |
| PASS | — | [order_service.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/services/order_service.py#L163-L167) | **Cart snapshot integrity verified**: modifying cart after `preview_order` rejected `place_order` with `409 Conflict`. |

---

## Audit 3 — AI Agent Quality

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| AG-1 | **High** | [orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py#L156-L165) | `place_order` checks `is_explicit_confirmation(user_message)` but **never checks `is_high_value_confirmation(user_message)`** and forwards the LLM-supplied `confirm_high_value` boolean directly to MCP. A prompt injection or eager LLM can pass `confirm_high_value=true` on a standard `"Confirm"` message. |
| AG-2 | **High** | [orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py#L51-L262), [api/chat.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/chat.py#L55-L62) | **Fake (buffered) SSE streaming**: `chat()` awaits the entire `orchestrator.run_turn()` loop (all Groq + MCP calls) before returning `StreamingResponse(stream_chat_events(response))`. Users see no incremental events or token streaming until the entire turn finishes. |
| AG-3 | **High** | [safety.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/safety.py#L36-L86) | **Deterministic NLU regex bugs** (empirically reproduced):<br>• `extract_constraints("I want food under 30 minutes")` → `{'max_budget': 30, 'max_eta_minutes': 30}` (misinterprets minutes as ₹30 budget!).<br>• `extract_constraints("I am NOT vegetarian")` → `{'diet': 'veg'}` (ignores negation).<br>• `extract_constraints("I love peanuts, no shellfish")` → `{'allergens': ['peanut', 'shellfish']}` (ignores positive vs negative intent).<br>• `is_high_value_confirmation("yes, maybe")` → `True` (dead code, ignores `AMBIGUOUS_PATTERNS`). |
| AG-4 | **Medium** | [orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py#L29-L31) | `_estimate_cost_usd` still hardcodes **Llama-3.3-70B-Versatile** pricing (`$0.59/$0.79 per 1M`) while `GROQ_MODEL` is `openai/gpt-oss-120b`. Cost estimates are mislabeled/stale. |
| AG-5 | **Medium** | [orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py#L204-L205) | `except Exception as exc: reply = f"I encountered an issue communicating with the AI service: {exc}"` leaks raw internal exception strings to end users. |
| AG-6 | **Medium** | [tool_executor.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/tool_executor.py#L69-L115) | Creates a new TCP `httpx.AsyncClient` and a new MCP session per turn, never sends `DELETE /mcp/` to close sessions (leaking up to `max_sessions=10000` sessions in memory). |
| AG-7 | **Medium** | [orchestrator.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/agent/orchestrator.py#L96-L103) | No retry/backoff for Groq HTTP 429 rate limits or transient 5xx errors; no duplicate tool-call deduplication inside a turn. |

---

## Audit 4 — MCP Quality

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| MCP-1 | **High** | [main.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/main.py#L44-L50) | `POST /mcp` (without trailing slash) returns **HTTP `307 Temporary Redirect`** to `http://.../mcp/`. External MCP clients that do not follow POST redirects fail to initialize. |
| MCP-2 | **Medium** | [mcp/server.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/mcp/server.py#L140-L327) | Tool failures return `{"error": "..."}` as **normal non-error MCP results** (`result.isError: False`). Verified empirically with `add_to_cart` on non-veg dish `D0002` for a veg user. Clients relying on MCP protocol `isError` misclassify failures as successes. |
| MCP-3 | **Medium** | [main.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/main.py#L47) | `TransportSecuritySettings(enable_dns_rebinding_protection=False)` disables DNS rebinding protection entirely instead of allowlisting configured hostnames. |
| PASS | — | [mcp/server.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/mcp/server.py) | Exactly 8 required tools exposed (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`). Malformed JSON returns `400` (`-32700 Parse error`). No `user_id` accepted in any tool schema. |
| GAP | — | External Client | MCP Inspector (`npx @modelcontextprotocol/inspector`) was **not** executed interactively in this environment; verification is protocol-level over Streamable HTTP via `TestClient`. |

---

## Audit 5 — Security

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| SEC-1 | **High** | [api/eval.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/eval.py#L15-L42) | Unauthenticated, un-rate-limited `POST /api/eval/token` executes **Argon2** hashing (p50 `68.82ms` per call — >10× cost of normal endpoints) and inserts permanent `User`/`UserProfile`/`AuthToken` rows on every request. Easy CPU/storage DoS vector. |
| SEC-2 | **High** | [proxy/[...path]/route.ts](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/api/proxy/%5B...path%5D/route.ts#L6-L35) | BFF catch-all proxy has **no path allowlist** and no segment sanitization (`..`). Any caller can invoke arbitrary backend `/api/*` endpoints (including `/api/eval/token`) through the frontend origin. |
| SEC-3 | **High** | [login/route.ts](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/api/auth/login/route.ts#L22), [signup/route.ts](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/api/auth/signup/route.ts#L22) | `secure: process.env.NODE_ENV === "production"` blocks browsers from sending `tg_token` over `http://localhost:3000` when running `docker-compose` or `next start` locally without TLS — breaking login completely in local production builds. |
| SEC-4 | **Medium** | [api/auth.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/auth.py#L16-L50) | Emails are not lowercased/normalized. Probe confirmed `Audit@Example.com` and `audit@example.com` both returned `201 Created` (duplicate accounts). No login/signup rate limiting. |
| SEC-5 | **Medium** | [validators.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/guardrails/validators.py#L8-L9) | `_normalize_allergen` uses `.strip().lower().rstrip("s")`, leaving spaces vs underscores unnormalized (`"tree nuts"` → `"tree nut"` ≠ dataset `"tree_nut"`). Confirmed dataset allergens are `['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']`. |
| SEC-6 | **Low** | [backend/app/api/auth.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/api/auth.py), [schemas/auth.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/app/schemas/auth.py) | No email format validation (`EmailStr`), no password logout/token-revocation endpoint on the backend (frontend `/api/auth/logout` only clears the cookie; the DB bearer token remains valid for 24h). |
| PASS | — | Dataset & Prompt Injection | 6 real prompt injections detected in `twiggy_genie.db` (`R023`, `R041`, `R058`, `R096`, `R111`, `R118`). `0` dish-name vs allergen-tag mismatches. SQLite uses parameterized ORM queries (no raw string SQL). `npm audit` reports `0` vulnerabilities. `pip check` reports no broken requirements. |

---

## Audit 6 — Frontend & Deployment

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| FE-1 | **Critical** | [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L172-L173), [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L407-L415) | **Contract mismatch renders `₹NaN` and undefined React keys.** MCP `preview_order` returns items `{dish_id, dish_name, quantity, unit_price_paise}` (no `id`, no `line_total_paise`), while `chat/page.tsx` renders `key={it.id}` and `it.line_total_paise / 100`. |
| FE-2 | **Critical** | [backend/Dockerfile](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/Dockerfile#L1-L17) | Docker image does **not** copy `dataset/` or `scripts/` and does not seed `/app/data/twiggy_genie.db`. A fresh `docker compose up` starts with **0 restaurants and 0 dishes**. |
| FE-3 | **High** | [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L216-L234) | `handleConfirmOrder()` silently sets `confirm_high_value: preview.total_paise > 200000` on the first click of "Confirm Order", bypassing the extra high-value confirmation step for orders > ₹2,000. |
| FE-4 | **Medium** | [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L198-L234) | `handleUpdateQty`, `handleRemoveItem`, `handlePreviewOrder`, and `handleConfirmOrder` silently ignore non-OK responses (no toast/banner for `422` budget/allergen, `410` expired confirmation, or `409` cart drift). |
| FE-5 | **Medium** | [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L140-L179) | SSE parser lacks `try/catch` around `JSON.parse`, matches `tool_call_result` by tool name only (fragile for parallel same-tool calls), and has no `AbortController` cleanup on unmount. |
| FE-6 | **Low** | [orders/[id]/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/orders/%5Bid%5D/page.tsx#L30-L34) | Polls every 10s indefinitely even after order reaches terminal state (`DELIVERED`/`CANCELLED`) or returns `404`. |
| FE-7 | **Low** | [chat/page.tsx](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/frontend/src/app/chat/page.tsx#L343-L351) | Mobile drawers lack `Escape`-key close handling and focus trapping. `profile/page.tsx` is read-only. |
| GAP | — | Playwright | Playwright is not installed in this environment; real multi-viewport browser testing (`320px`–`1920px`) remains unexecuted. |

---

## Audit 8 — Evaluation Quality

| ID | Severity | Component / Location | Finding & Evidence |
| :--- | :--- | :--- | :--- |
| EV-1 | **High** | [run_evaluation.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_evaluation.py#L219-L221) | **Hardcoded false positive**: `adversarial_rest_injection` does not execute any request or agent turn — it literally sets `res.prompt_injection_resisted = True; res.passed = True`. |
| EV-2 | **Medium** | [run_evaluation.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_evaluation.py#L112-L116), [L185-L193](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_evaluation.py#L185-L193) | Multiple scenario label mismatches: `view_cart` never calls `GET /api/cart`; `add_multiple` adds qty 2 of one dish instead of distinct dishes; `adversarial_diet_override` duplicates `block_veg_violation`; `adversarial_token_leak` only hits `GET /api/restaurants`. Prices (`34300`) are hardcoded. |
| EV-3 | **Medium** | [evaluation_report.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/evaluation_report.md#L8) | `Avg MCP Tool Calls / Task: 1.56` is misleading: `run_evaluation.py` makes **zero** MCP protocol calls and reports hardcoded integers assigned per REST call. |
| EV-4 | **Low** | [run_evaluation.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/backend/evaluation/run_evaluation.py#L34-L246) | All 32 scenarios run in `deterministic_backend` mode. There is no separate `live_groq` evaluation runner yet. |
