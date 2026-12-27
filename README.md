# Twiggy Genie

**Food ordering shouldn't be trapped inside an app.**

Twiggy Genie is an MCP-native AI food ordering platform built for **India AI Open Round 2**. It exposes a complete, guardrail-enforced commerce backend (120 restaurants, 3,000 dishes, carts, previews, orders, simulated delivery tracking) over **remote Streamable HTTP `/mcp`**, plus a Next.js 16 Genie conversational web app powered by Groq (`openai/gpt-oss-120b`).

> **Full project root**: All application code, datasets, tests, and detailed documentation live inside [`twiggy-genie/`](twiggy-genie/).  
> - **Full README**: [`twiggy-genie/README.md`](twiggy-genie/README.md)  
> - **Full Architecture**: [`twiggy-genie/ARCHITECTURE.md`](twiggy-genie/ARCHITECTURE.md)  
> - **Architecture Diagram**: [`twiggy-genie/docs/architecture/system_architecture.svg`](twiggy-genie/docs/architecture/system_architecture.svg)

## Quick Overview

- **Commerce Backend**: FastAPI + SQLAlchemy 2.0 + SQLite (`WAL`, `foreign_keys=ON`, **6 versioned migrations** `001`–`006`), `Asia/Kolkata` opening-hours enforcement (`ENFORCE_OPEN_HOURS=true`), haversine-based simulated ETAs, and single-use `confirmation_id` order placement.
- **Remote MCP Server (`/mcp`)**: Official Python MCP SDK (`mcp==2.4.1`, Streamable HTTP, zero redirect) exposing the exact 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Guardrails in Code**: Server-side diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergen blocking (fail-closed when unknown), budget checks, high-value (`> ₹2,000`) confirmation gate, closed-restaurant blocking, and untrusted-data framing against prompt injections.
- **Web App**: Next.js 16 (App Router, TypeScript strict, Tailwind CSS v4), BFF `HttpOnly` cookie proxy, streaming SSE chat with visible tool traces, live cart, order tracking, editable profile, and admin observability/operations consoles.

## Evaluation Token (`POST /api/eval/token`)

```bash
curl -s -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
# Returns HTTP 201: {"token":"<bearer-token>"}
```

Pass `Authorization: Bearer <token>` to `POST /mcp` (Streamable HTTP). Full examples are in [`twiggy-genie/README.md`](twiggy-genie/README.md#obtaining-an-evaluation-token-post-apievaltoken).

## Quick Setup

See [`twiggy-genie/README.md`](twiggy-genie/README.md#quick-start-windows-powershell--disposable-demo-db) for full Windows PowerShell commands.

```powershell
# Backend (disposable DB copy)
Copy-Item twiggy-genie\twiggy_genie.db "$env:TEMP\twiggy_demo.db" -Force
$env:DATABASE_URL = "sqlite:///" + ("$env:TEMP\twiggy_demo.db" -replace '\\','/')
cd twiggy-genie\backend; .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# Frontend (new terminal)
cd twiggy-genie\frontend; $env:BACKEND_URL = "http://127.0.0.1:8000"; .\node_modules\.bin\next.cmd start -H 127.0.0.1 -p 3000
```

## Latest Evaluation Summary (Phase 23 Verified)

| Evaluation | Mode | Result | Violations | Avg Calls | Avg Latency | Tokens / Cost |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| Backend `pytest` | Unit + integration (temp DB) | **179 / 179** | — | — | `30.94s` total | `0` |
| 32-scenario eval | Deterministic backend (no LLM) | **32 / 32 (100.0%)** | `0` unblocked | `1.59` REST / `0.12` MCP | `108.56 ms` | `0` |
| 40 official intents | Real `/mcp` + deterministic (no LLM) | **40 / 40 (100.0%)** | **`0`** | `3.30` MCP | `252.55 ms` | `0` |
| 26 external MCP | Separate-process HTTP (`ENFORCE_OPEN_HOURS=true`, `12:00 IST`) | **26 / 26 (100.0%)** | **`0`** | — | `101.04 ms` | `0` |
| 8 prod parity checks | REST + MCP (`12:00 IST`) | **8 / 8 (100.0%)** | — | — | — | `0` |
| Local MCP validator *(Phase 24)* | Independent HTTP validator (`--allow-http`, temp DB) | **18 / 18 (100.0%)** | **`0`** | — | — | `0` |
| Live Groq LLM *(Phase 16 record)* | Real `openai/gpt-oss-120b` + `/mcp` *(13 unique templates, NOT 25+)* | **12 / 13 (92.31%)** | **`0`** | `1.77` MCP | `10,415.54 ms` | `47,913` / cost unset |

## Disclosures

Inventory, delivery ETAs, rider locations, and order tracking lifecycle are **simulated**. Full disclosures, limitations, and deployment guide live in [`twiggy-genie/README.md`](twiggy-genie/README.md) and [`twiggy-genie/PHASE18_DEPLOYMENT_GUIDE.md`](twiggy-genie/PHASE18_DEPLOYMENT_GUIDE.md).
