# Operation Titanium — Risk Register (`TITANIUM_RISK_REGISTER.md`)

| Rank | ID | Severity | Area | Risk Summary | Reproduction / Evidence | Effort | Competition Impact |
| :---: | :--- | :---: | :--- | :--- | :--- | :---: | :--- |
| 1 | DB-1 | **Critical** | Database | Live `twiggy_genie.db` has Phase 1 schema; `POST /api/orders/preview` crashes HTTP 500 | `no column named user_id` in `order_confirmations` | S (15m) | **Demo-breaker**: checkout completely broken on disk DB |
| 2 | BA-1 | **Critical** | Config | `config.py` loads `.env` from CWD (`backend/`), ignoring `twiggy-genie/.env` | `settings.groq_api_key loaded from CWD .env: False` | S (10m) | **Demo-breaker**: Genie agent fails to find API key |
| 3 | DB-2 | **Critical** | Commerce | Concurrent `add_to_cart` creates duplicate `Cart` & `CartItem` rows for 1 user | 8 threads → 8 `Cart` rows, 8 `CartItem` rows | M (1h) | Corrupts cart state under parallel requests |
| 4 | FE-1 | **Critical** | Frontend | SSE `preview_order` item shape lacks `id`/`line_total_paise` → renders `₹NaN` | `chat/page.tsx:408-414` vs `mcp/server.py:216-223` | S (15m) | Visible broken price in live demo |
| 5 | FE-2 | **Critical** | Docker | `backend/Dockerfile` omits `dataset/` & `scripts/`; fresh container has 0 dishes | Inspect `backend/Dockerfile` | S (30m) | Deployment starts with empty catalog |
| 6 | MCP-1 | **High** | MCP | `POST /mcp` returns `307 Temporary Redirect` to `/mcp/` | Probe: `307 Location: .../mcp/` | S (30m) | Breaks strict external MCP evaluators hitting `/mcp` |
| 7 | AG-1 | **High** | Safety | Agent passes LLM-chosen `confirm_high_value` without user check | `orchestrator.py:156-165` | S (20m) | High-value > ₹2,000 guardrail bypass risk |
| 8 | AG-2 | **High** | UX/Perf | SSE endpoint buffers entire agent loop before streaming first event | `api/chat.py:55-62` | L (2-4h) | Multi-second blank wait during demos |
| 9 | AG-3 | **High** | Agent NLU | Regex bugs: `"under 30 minutes"` → `max_budget=30`; `"NOT vegetarian"` → `veg` | Reproduced directly in Python | M (1h) | Wrong constraints & confusing recommendations |
| 10 | FE-3 | **High** | Safety | UI auto-sets `confirm_high_value: true` on first Confirm click | `chat/page.tsx:217` | S (20m) | Weakens ₹2,000 extra confirmation UX |
| 11 | SEC-1 | **High** | Security | Unauthenticated `/api/eval/token` runs Argon2 (69ms) with no rate limit | Benchmark: p50 `68.82ms` | M (1h) | Trivial CPU/DB DoS |
| 12 | SEC-2 | **High** | Security | BFF proxy `/api/proxy/[...path]` has no path allowlist | Inspect `proxy/[...path]/route.ts` | S (30m) | Allows proxying arbitrary `/api/*` paths |
| 13 | SEC-3 | **High** | Auth | `secure: NODE_ENV === "production"` breaks HTTP localhost cookies in Docker | Inspect `login/route.ts`, `signup/route.ts` | S (15m) | Login fails on `http://localhost:3000` in Docker |
| 14 | EV-1 | **High** | Evaluation | `adversarial_rest_injection` is a hardcoded `passed = True` no-op | `run_evaluation.py:219-221` | M (1h) | Inflates reported evaluation score |
| 15 | MCP-2 | **Medium** | MCP | Tool errors return `result.isError: False` with JSON `{"error": ...}` | Verified on `add_to_cart(D0002)` | S (30m) | External MCP clients misread errors as success |
| 16 | DB-3 | **Medium** | Commerce | Budget check excludes delivery fee in cart, includes it in preview | ₹350 budget: add ₹343 → `200`, preview ₹383 → `422` | S (20m) | Confusing late rejection at checkout |
| 17 | SEC-4 | **Medium** | Auth | Case-sensitive emails allow duplicate accounts (`Audit@` vs `audit@`) | Probe returned `201, 201` | S (15m) | Account duplication / login confusion |
| 18 | SEC-5 | **Medium** | Safety | `"tree nuts"` normalizes to `"tree nut"` ≠ dataset `"tree_nut"` | Inspect `validators.py:8-9` | S (10m) | **Missed allergen block** for space-separated input |
| 19 | BA-2 | **Medium** | API | No `CORSMiddleware`; `OPTIONS` returns `405` | Probe returned `405`, `ACAO: None` | S (15m) | Blocks browser-based external clients |
| 20 | AG-4 | **Medium** | Observability | Cost estimator uses Llama-3.3-70B rates for `openai/gpt-oss-120b` | `orchestrator.py:29-31` | S (15m) | Inaccurate API cost reporting |
| 21 | DB-5 | **Low** | Commerce | No dish inventory/stock column; availability tied only to `restaurant.is_open` | Inspect `Dish` table columns | L | Documented limitation (not required by dataset) |
| 22 | FE-6 | **Low** | Frontend | Order tracking polls every 10s after terminal states | `orders/[id]/page.tsx:30-34` | S (10m) | Unnecessary network traffic |
