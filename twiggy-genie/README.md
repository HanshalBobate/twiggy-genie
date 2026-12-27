# Twiggy Genie

**Food ordering shouldn't be trapped inside an app.**

Twiggy Genie lets AI assistants discover restaurants, explore menus, build carts, preview orders, place confirmed orders, and track deliveries through the **Model Context Protocol (MCP)**.

One commerce backend. Eight MCP tools. Multiple AI assistants. No website dependency.

*Built for India AI Open Round 2.*

![Twiggy Genie Architecture](docs/architecture/system_architecture.svg)

---

## Why MCP Matters Here

Most food ordering platforms lock their discovery, cart, and checkout logic inside a proprietary web or mobile UI. **Twiggy Genie** exposes its complete, guardrail-enforced commerce backend over **remote Streamable HTTP `/mcp`** (using the official Python MCP SDK `mcp==2.4.1`), so:

- **External AI assistants** can authenticate with a Bearer token and order food headlessly — zero Twiggy Genie frontend or internal imports required.
- **Safety lives in the backend, not the prompt**: diet restrictions, allergen blocking (fail-closed when allergen data is unknown), budget limits, opening-hours enforcement (`Asia/Kolkata`, including overnight windows), single-use confirmation IDs, and high-value (`> ₹2,000`) approval checks are enforced deterministically on the server for *every* REST and MCP caller.
- **Full observability**: both website-originated agent turns and direct external `/mcp` tool calls appear in the admin-only `/admin/observability` dashboard with secret redaction and zero duplicate traces.

## The Eight Mandatory MCP Tools

Endpoint: `POST /mcp` (and `/mcp/`, zero redirects) · Header: `Authorization: Bearer <TOKEN>` · Monetary values in integer `*_paise` (`100 paise = ₹1`).

| # | Tool | Purpose |
| :---: | :--- | :--- |
| 1 | `search_restaurants` | Filter restaurants by city, cuisine, rating, price band, ETA (`prep + distance`), and vegetarian availability (exposes `has_vegetarian_options`, `is_vegetarian_only`, effective `is_open`, `open_hours`, `eta_is_simulated: true`). |
| 2 | `get_menu` | Retrieve restaurant details and dishes with structured `veg_type`, `jain_friendly`, `spice_level`, `allergens`, and `price_paise`. |
| 3 | `add_to_cart` | Add a dish to the authenticated user's cart (enforces open restaurant, opening hours, single-restaurant cart, diet, allergens, and budget). |
| 4 | `view_cart` | View the authenticated user's cart items and server-calculated subtotal. |
| 5 | `preview_order` | Re-validate guardrails, compute fees & simulated ETA, and issue a single-use 5-minute `confirmation_id`. |
| 6 | `place_order` | Atomically place an order using a valid `confirmation_id` (`confirm_high_value=true` required above `₹2,000`). |
| 7 | `track_order` | Track the simulated delivery lifecycle and status history of an owned order. |
| 8 | `cancel_order` | Cancel an eligible owned order (releases simulated inventory reservations). |

Zero tools accept a `user_id` argument — identity is bound server-side from the validated Bearer token. All business-rule rejections on `CallToolResult` tools return MCP-compliant `isError: true`.

*(Schema note: all 8 tools expose typed JSON `inputSchema`. On `mcp==2.4.1`, `search_restaurants` and `view_cart` also emit formal `outputSchema`; the other 6 return `CallToolResult` directly so the SDK omits formal `outputSchema` in order to emit native `isError: true`. See `artifacts/phase21/MCP_SCHEMA_AUDIT.md`.)*

---

## Obtaining an Evaluation Token (`POST /api/eval/token`)

Every automated or external MCP test must obtain a fresh per-user Bearer token via `POST /api/eval/token`.

### Request Body

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Bengaluru",
  "budget": 500
}
```

- `diet` *(required)*: `"veg"` | `"jain"` | `"eggetarian"` | `"nonveg"`
- `allergens` *(optional, default `[]`)*: list of strings (e.g., `["peanuts", "dairy"]`)
- `city` *(optional)*: string (e.g., `"Bengaluru"`, `"Nagpur"`)
- `budget` *(optional)*: integer rupees (converted server-side to `budget_paise = budget * 100`)

### Response (`HTTP 201 Created`)

```json
{
  "token": "<generated-bearer-token>"
}
```

Each call creates a **brand-new isolated user and profile** with a unique, cryptographically random Bearer token (`24h` expiry; default rate limit `120 req/min/IP`).

### Using the Token with `/mcp`

```powershell
# PowerShell example
$tok = (Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}').token

# Pass as Bearer token on Streamable HTTP MCP requests:
#   POST http://127.0.0.1:8000/mcp
#   Authorization: Bearer $tok
#   Accept: application/json, text/event-stream
#   Content-Type: application/json
```

```bash
# curl example
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

curl -s -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'
```

---

## Tech Stack

- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2.0, SQLite (`WAL`, `foreign_keys=ON`, **6 versioned migrations** `001`–`006`), Pydantic v2
- **MCP**: Official Python MCP SDK (`mcp==2.4.1`, Streamable HTTP transport)
- **AI Agent**: Groq API (`openai/gpt-oss-120b`, configurable via `GROQ_MODEL`)
- **Frontend**: Next.js 16 (App Router, Turbopack), React, TypeScript strict, Tailwind CSS v4, BFF `HttpOnly` cookies
- **Dataset**: 120 restaurants, 3,000 dishes, 40 sample intents (`dataset/raw/extracted/twiggy_genie_v1/`)

---

## Quick Start (Windows PowerShell — Disposable Demo DB)

```powershell
# 1. Start backend against a disposable copy of the database
$proj = "twiggy-genie"
$demoDb = Join-Path $env:TEMP "twiggy_demo.db"
Copy-Item "$proj\twiggy_genie.db" $demoDb -Force
$env:DATABASE_URL = "sqlite:///" + ($demoDb -replace '\\','/')
cd "$proj\backend"
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# 2. Start the production Next.js frontend (new terminal)
cd twiggy-genie\frontend
$env:BACKEND_URL = "http://127.0.0.1:8000"
.\node_modules\.bin\next.cmd start -H 127.0.0.1 -p 3000
```

```powershell
# 3. Connect the standalone external MCP client (new terminal, zero internal imports)
cd twiggy-genie\examples\external_mcp_client
..\..\backend\.venv\Scripts\python.exe demo.py --base-url http://127.0.0.1:8000 --dry-run
```

---

## Verification & Evaluation Results

All deterministic suites below reflect **verified Phase 23 results** (disposable SQLite copies; no LLM invoked for deterministic suites). Only the local independent MCP validator (`scripts/validate_remote_mcp.py --allow-http`, **`18/18`**) was freshly re-run in Phase 24. The live Groq LLM benchmark was **not** re-run in Phases 21–24 to preserve API quota; its historical Phase 16 record is reported transparently below.

### 1. Backend Test Suite (`pytest`)
- **Mode**: Automated unit & integration tests (in-process `TestClient` + temp SQLite; scripted mocks for Groq unit tests, real MCP mount for MCP tests)

| Suite | Passed | Failed | Warnings | Duration | Exit |
| :--- | ---: | ---: | ---: | ---: | :---: |
| `pytest tests -q` | **179 / 179** | 0 | 28 *(Starlette 422 deprecation)* | `30.94s` | `0` |

### 2. 32-Scenario Deterministic Backend Evaluation
- **Mode**: `deterministic_backend` (`evaluation/run_evaluation.py` — no LLM; tests REST + MCP + guardrails + prompt-injection resistance)

| Scenarios | Task Success | Constraint Violations | Avg REST Calls | Avg MCP Calls | Avg Latency | Tokens / Cost |
| ---: | ---: | :---: | ---: | ---: | ---: | :--- |
| **32** | **32 / 32 (100.0%)** | `0` *(3 diet, 2 allergen, 1 budget, 5 unauth blocked)* | `1.59` | `0.12` | `108.56 ms` | `0` tokens / N/A *(no LLM)* |

### 3. 40 Official Dataset Intents — Deterministic MCP Evaluation
- **Mode**: `deterministic_mcp_path_no_llm` (`evaluation/run_official_intents.py` — real Streamable HTTP `/mcp` mount + `POST /api/eval/token` + **no LLM** orchestration)

| Scenarios | Task Success | Constraint Violations | Avg MCP Tool Calls | Avg Latency | Tokens / Cost |
| ---: | ---: | ---: | ---: | ---: | :--- |
| **40** | **40 / 40 (100.0%)** | **0** | `3.30` | `252.55 ms` | `0` tokens / N/A *(no LLM)* |

### 4. 26-Scenario External HTTP MCP Evaluation (Production Opening Hours)
- **Mode**: Separate-process pure-HTTP client (`examples/external_mcp_client/eval_external_mcp.py`, zero backend imports) against `prod_clock_server.py` (`ENFORCE_OPEN_HOURS=true`, frozen `12:00 IST`)

| Scenarios | Task Success | Avg Latency | Exit |
| ---: | ---: | ---: | :---: |
| **26** | **26 / 26 (100.0%)** | `101.04 ms` | `0` |

### 5. Additional Production Opening-Hours & MCP Parity Checks
- **Mode**: Real HTTP requests against `prod_clock_server.py` (`ENFORCE_OPEN_HOURS=true`, frozen `12:00 IST`), verifying REST `GET /api/restaurants` and MCP `search_restaurants`/`get_menu`/`add_to_cart` parity

| Check | Result |
| :--- | :---: |
| Exact 8 MCP tools exposed | **PASS** |
| `R001` (`10:00-23:00`) open in REST & MCP at `12:00 IST` | **PASS** |
| `R013` (`is_open=0`) closed in REST & MCP + cart rejected `isError=true` | **PASS** |
| `R010` (`18:00-02:00` overnight) closed in REST & MCP + cart rejected `isError=true` | **PASS** |
| Non-veg dish rejected for veg user (`isError=true`) | **PASS** |
| REST `GET /api/restaurants?is_open=true` excludes `R010` at `12:00 IST` | **PASS** |
| **Total** | **8 / 8 (100%)** |

### 6. Live Groq LLM Benchmark (Stratified Unique Templates — Phase 16 Record)
- **Mode**: Real `openai/gpt-oss-120b` inference via Groq API + real Streamable HTTP `/mcp` (`evaluation/run_official_llm_eval.py`)
- **Scope disclosure**: Covered **13 unique intent templates** (IDs `1..13`), **NOT 25+ intents**, due to Groq free-tier `8,000 TPM` / daily `TPD` limits. IDs `14..40` repeat templates `7..13` across cities.

| Scenarios | Task Success | Failed | Constraint Violations | Avg MCP Calls | Avg Latency | Tokens (Prompt / Completion / Total) | Estimated Cost |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- | :--- |
| **13** | **12 / 13 (92.31%)** | `1` *(ID #9: upstream Groq `400 tool_use_failed`)* | **0** | `1.77` | `10,415.54 ms` | `42,211` / `5,702` / **`47,913`** | Unavailable *(`GROQ_INPUT_PRICE_PER_1M` / `GROQ_OUTPUT_PRICE_PER_1M` unset)* |

*(Phase 17 added bounded `tool_use_failed` retry recovery with strict JSON validation; the expanded 25-intent live Groq run hit upstream `429 Retry-After: 864s` and was stopped honestly rather than fabricated.)*

### Reproducing Evaluations

```powershell
cd twiggy-genie\backend
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe -m evaluation.run_evaluation
.venv\Scripts\python.exe -m evaluation.run_official_intents
```

---

## Submission Package & Guides

- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture & module layout
- [submission/](submission/) — Concise judge-ready package (`PROJECT_OVERVIEW.md`, `PROBLEM_AND_SOLUTION.md`, `TECHNICAL_ARCHITECTURE.md`, `MCP_TOOL_CATALOG.md`, `DEMO_SCRIPT.md`, `KNOWN_LIMITATIONS.md`, `VIDEO_STORYBOARD.md`)
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — 3–5 minute reproducible judge-day script with offline fallback
- [VIDEO_STORYBOARD.md](VIDEO_STORYBOARD.md) — 2–3 minute competition video storyboard
- [docs/MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md) · [docs/MCP_EXTERNAL_CLIENTS.md](docs/MCP_EXTERNAL_CLIENTS.md)
- [OBSERVABILITY_ARCHITECTURE.md](OBSERVABILITY_ARCHITECTURE.md) · [COMMERCE_ARCHITECTURE.md](COMMERCE_ARCHITECTURE.md) · [PHASE18_DEPLOYMENT_GUIDE.md](PHASE18_DEPLOYMENT_GUIDE.md)
- [artifacts/phase21/PHASE21_REPORT.md](artifacts/phase21/PHASE21_REPORT.md)

## Simulation & Environment Disclosures

- **Simulated data**: Inventory counts, delivery ETAs, rider locations, and order tracking lifecycle are simulated — Twiggy Genie does **not** connect to live restaurant POS systems or GPS delivery networks.
- **Docker status**: `Dockerfile`s, `entrypoint.py`, and `docker-compose.yml` passed static inspection, but runtime Docker verification is **BLOCKED** in this environment because `com.docker.service` is stopped.
- **MCP Inspector**: Not executed interactively in this environment; protocol compatibility was verified over live HTTP using standalone pure-HTTP Python MCP SDK clients.
- **Public deployment**: Not yet deployed publicly; local results do not guarantee public endpoint availability.
