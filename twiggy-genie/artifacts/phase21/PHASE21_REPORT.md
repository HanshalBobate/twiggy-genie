# Operation Titanium — Phase 21 Report (`PHASE21_REPORT.md`)
## Competition Blocker Resolution

**Status**: All local compliance gaps addressed & verified. **Nothing committed, pushed, published, or deployed.** Waiting for your explicit approval.

---

## 1. Fixes Completed Locally

1. **REST Opening-Hours Consistency (`backend/app/services/delivery.py`, `backend/app/api/commerce.py`, `backend/app/mcp/server.py`)**
   - Added single shared helper `is_restaurant_effectively_open(is_open_flag, open_hours, enforce_open_hours=True, now_utc=None)` in `delivery.py` — zero duplicated availability logic.
   - Updated REST `GET /api/restaurants` (both `is_open` filtering and returned `out.is_open`) and `GET /api/restaurants/{restaurant_id}` to compute effective availability via `is_restaurant_effectively_open()`, matching MCP `search_restaurants` and `get_menu`.
   - Preserves existing response schemas, filters, `Asia/Kolkata` timezone (`UTC+05:30` fallback), overnight windows (`18:00-02:00`), and fail-closed behavior on malformed hours.
   - Added 3 regression tests in `backend/tests/test_phase21_open_hours.py` (midday `12:00 IST`, overnight `01:00 IST`, early morning `04:00 IST`, malformed hours fail-closed, list/detail parity).

2. **README Completion (`twiggy-genie/README.md`)**
   - Added complete `POST /api/eval/token` documentation (request schema, `HTTP 201` response, PowerShell & `curl` examples, `/mcp` Bearer usage).
   - Added 6 separate, clearly labeled evaluation tables (`136/136` pytest, `32/32` deterministic backend, `40/40` official deterministic MCP intents, `26/26` external HTTP MCP with `ENFORCE_OPEN_HOURS=true`, `8/8` prod opening-hours/REST-MCP parity checks, and `12/13` Phase 16 live Groq LLM record — honestly disclosing `<25` live LLM coverage and unset pricing env vars).
   - Updated migration count from `5` to **`6` versioned migrations** (`001`–`006`).

3. **Repository Root Verification & Documentation Entry Points**
   - Verified `git rev-parse --show-toplevel` = `C:/Users/bobat/OneDrive/Desktop/Hackathon/India AI Open` (only `.gitignore` existed at root).
   - Added concise root-level `README.md` and `ARCHITECTURE.md` pointing cleanly to the authoritative `twiggy-genie/` documents so anyone opening the GitHub repository immediately sees the product, architecture, setup, eval results, MCP connection details, and eval token instructions.

4. **MCP Output Schema Audit (`MCP_SCHEMA_AUDIT.md`)**
   - Verified live via `mcp_server.list_tools()` on `mcp==2.4.1`: **8/8** tools emit typed `inputSchema`; **2/8** (`search_restaurants`, `view_cart`) emit formal `outputSchema`; **6/8** return `CallToolResult` directly so `mcp==2.4.1` omits formal `outputSchema` in order to emit native `isError=True`. No risky SDK hack introduced.

---

## 2. Fresh Verified Phase 21 Regression Results
*(Window: `2026-12-27T11:11:02+05:30` → `11:12:03+05:30`, disposable temp SQLite DBs only)*

| Check | Exit | Exact Result |
| :--- | :---: | :--- |
| Backend `pytest tests -q` | `0` | **`136 passed, 0 failed`** (`16` Starlette 422 warnings, `24.56s`) |
| 32-Scenario Deterministic Eval | `0` | **`32/32 (100.0%)`**, `avg_rest=1.59`, `avg_mcp=0.12`, `avg_lat=109.62 ms` |
| Official 40-Intent Deterministic MCP Eval | `0` | **`40/40 (100.0%)`**, `violations=0`, `avg_mcp=3.3`, `avg_lat=186.9 ms` |
| External HTTP MCP 26-Scenario (`ENFORCE_OPEN_HOURS=true`, `12:00 IST`) | `0` | **`26/26 (100.0%)`**, `avg_lat=73.85 ms` |
| Extra Prod Opening-Hours & REST/MCP Parity Checks | `0` | **`8/8`** (incl. `rest_list_excludes_r010_at_12_ist`) |
| Frontend `npm run typecheck` | `0` | **`0` errors** |
| Frontend `npm run build` | `0` | **`0` errors**, `13` pages (`515ms` static gen) |
| Secret Scan (`git grep`) | `0` | **`0` hits** |
| Live DB Integrity | `0` | `120` restaurants, `3,000` dishes, `0` users/orders/`ai_traces`, `6` migrations, **`0` FK errors** |

*(Live Groq LLM benchmark NOT re-run in Phase 21 per strict quota rule; Phase 16 record remains `12/13 (92.31%)`, `0` violations, `47,913` tokens.)*

---

## 3. Remaining External Blockers (Awaiting Your Approval)
1. **Commit local changes** (`a6bc3c1` unpushed + `13` polished UI files + Phase 21 REST fix, tests, READMEs, and root docs).
2. **Push `main` & flip `HanshalBobate/twiggy-genie` from `PRIVATE` to `PUBLIC`**.
3. **Deploy backend + frontend publicly** per `DEPLOYMENT_FINAL_CHECKLIST.md` and run `scripts/validate_remote_mcp.py --base-url https://<domain>`.
4. **Optional**: Interactive **MCP Inspector** screenshot against the live HTTPS `/mcp` endpoint.
