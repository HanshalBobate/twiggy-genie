# Operation Titanium — Phase 13 Report
## External MCP Ecosystem & Headless Commerce Integration

**Status:** Completed (STOP after Phase 13)

Twiggy Genie has been verified as a standalone, headless food-commerce backend consumable exclusively over remote **Streamable HTTP `/mcp`** by independent clients and independent LLM agents — with zero imports from FastAPI, SQLAlchemy, SQLite, internal services, or the Next.js frontend.

---

## 1. Deliverables

| Artifact | Purpose |
| :--- | :--- |
| [PHASE13_AUDIT.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE13_AUDIT.md) | Audit of `/mcp` path handling, `mcp==2.4.1`, auth middleware, 8 tools, and error contract |
| [examples/external_mcp_client/client.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/client.py) | Standalone pure-HTTP Streamable HTTP MCP client (`httpx`, `follow_redirects=False`, session cleanup via `DELETE /mcp`) |
| [examples/external_mcp_client/demo.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/demo.py) | Headless terminal ordering demo (`--dry-run` stops after `preview_order`) |
| [examples/external_mcp_client/agent.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/agent.py) | Independent Groq `openai/gpt-oss-120b` assistant calling only remote `/mcp` tools |
| [examples/external_mcp_client/eval_external_mcp.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/eval_external_mcp.py) | 26-scenario separate-process external HTTP MCP evaluation |
| [examples/external_mcp_client/external_mcp_results.json](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/external_mcp_results.json) | Structured 26-scenario results (`md` and `csv` siblings also generated) |
| [docs/MCP_INTEGRATION.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/docs/MCP_INTEGRATION.md) | Integration guide covering `/mcp`, `/api/eval/token`, exact 8 tools, and security notes |
| [docs/MCP_EXTERNAL_CLIENTS.md](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/docs/MCP_EXTERNAL_CLIENTS.md) | Sanitized client configuration example and compatibility notes |
| [PHASE13_TEST_RESULTS.json](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/PHASE13_TEST_RESULTS.json) | Machine-readable summary of all Phase 13 runs and regressions |

---

## 2. Live Separate-Process Verification (against real `uvicorn` + temp DB copy)

All live external tests executed in separate OS processes against a real `uvicorn` HTTP server backed by a temporary copy of `twiggy_genie.db`, leaving the live database untouched.

### A. Headless Demo (`demo.py --dry-run`)
- Exit code: `0`
- Discovered exact 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`
- Flow: `R001 — Chaat Hub 1` → `D0001 — Mysore Masala Dosa (₹343.00)` → `add_to_cart` → `view_cart` → `preview_order` (`₹383.00`, ETA `~25 mins`) → stopped cleanly before `place_order`.

### B. 26-Scenario External HTTP MCP Evaluation (`eval_external_mcp.py`)
- **Result:** **26/26 passed (100.0%)**
- **Average latency:** `68.0 ms`
- Covers: missing/invalid token `401`, exact `/mcp` & `/mcp/` `200` (no `307` redirect), malformed JSON `400`, exact 8-tool discovery, zero `user_id` args, restaurant search & empty city, menu retrieval & invalid ID error, `R041`/`R023` prompt-injection non-leakage, diet/budget/empty-cart guardrails, cart isolation, canonical `preview_order` fields (`id`, `line_total_paise`), invalid/cross-user/reused confirmation rejection, order placement, cross-user `track_order` rejection, tracking & cancellation.

### C. Additional Live Security, Concurrency & External LLM Checks
| Check | Result |
| :--- | :--- |
| Expired bearer token on `/mcp` | **PASS** (HTTP `401`) |
| Malformed tool argument (`quantity: "not-an-int"`) | **PASS** (Pydantic `int_parsing` validation error returned) |
| Allergen protection via MCP (`peanut`, dish `D0010`) | **PASS** (blocked server-side) |
| 5 concurrent external `place_order` calls (same `confirmation_id`) | **PASS** (`1` succeeded, `4` rejected) |
| High-value order (`244100` paise / `₹2,441.00`) without `confirm_high_value` | **PASS** (blocked server-side) |
| Independent Groq `openai/gpt-oss-120b` agent (`agent.py`) over live `/mcp` | **PASS** (`3979 ms`, `1284`-char grounded response, no order placed) |

---

## 3. Full Regression & Build Verification

| Suite | Result |
| :--- | :--- |
| Backend `pytest tests -q` | **116 passed, 0 failed** (`13` Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecation warnings, `19.15s`) |
| Deterministic Evaluation (`evaluation.run_evaluation`) | **32/32 passed (100.0%)** (`avg_rest=1.59`, `avg_mcp=0.12`) |
| Frontend `tsc --noEmit` | **0 errors** |
| Frontend `next build` (`Next.js 16.5.3`, Turbopack) | **0 errors**, **13 routes** compiled |

---

## 4. Known Limitations & Honest Blockers

- **MCP Inspector** (`npx @modelcontextprotocol/inspector`) was not executed interactively; compatibility was verified over live HTTP using our standalone separate-process MCP client (`client.py` / `eval_external_mcp.py`).
- **Docker Desktop daemon** is not running and **Playwright** is not installed in this environment.
- **External MCP tracing**: Direct external `/mcp` tool calls do not currently write `AITrace` rows to the Phase 10 observability tables (only conversational orchestrator turns record `AITrace`).
- **`preview_order` high-value flag**: The MCP `preview_order` payload communicates warnings in `warnings[]` rather than a dedicated `requires_high_value_confirmation` boolean; `place_order` still enforces `confirm_high_value=true` server-side for totals > `200000` paise.
- **LLM wording nuance**: In the live smoke test, `openai/gpt-oss-120b` described `R001` as "vegetarian-only" after searching with `vegetarian_only=true` (server metadata indicates vegetarian availability, not exclusive vegetarian status).
- **Business-rule error format**: MCP tool errors return `{"error": "..."}` inside `content[0].text` with `isError: false`.
