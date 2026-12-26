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
- **Safety lives in the backend, not the prompt**: diet restrictions, allergen blocking, budget limits, single-use confirmation IDs, and high-value (`> ₹2,000`) approval checks are enforced deterministically on the server for *every* MCP caller.
- **Full observability**: both website-originated agent turns and direct external `/mcp` tool calls appear in the admin-only `/admin/observability` dashboard with secret redaction and zero duplicate traces.

## The Eight Mandatory MCP Tools

Endpoint: `POST /mcp` (and `/mcp/`, zero redirects) · Header: `Authorization: Bearer <TOKEN>` · Monetary values in integer `*_paise` (`100 paise = ₹1`).

| # | Tool | Purpose |
| :---: | :--- | :--- |
| 1 | `search_restaurants` | Filter restaurants by city, cuisine, rating, price band, ETA, and vegetarian availability (exposes `has_vegetarian_options`, `is_vegetarian_only`, `eta_is_simulated: true`). |
| 2 | `get_menu` | Retrieve restaurant details and dishes with structured `veg_type`, `jain_friendly`, `spice_level`, `allergens`, and `price_paise`. |
| 3 | `add_to_cart` | Add a dish to the authenticated user's cart (enforces open restaurant, single-restaurant cart, diet, allergens, and budget). |
| 4 | `view_cart` | View the authenticated user's cart items and server-calculated subtotal. |
| 5 | `preview_order` | Re-validate guardrails, compute fees & simulated ETA, and issue a single-use 5-minute `confirmation_id`. |
| 6 | `place_order` | Atomically place an order using a valid `confirmation_id` (`confirm_high_value=true` required above `₹2,000`). |
| 7 | `track_order` | Track the simulated delivery lifecycle and status history of an owned order. |
| 8 | `cancel_order` | Cancel an eligible owned order (releases simulated inventory reservations). |

Zero tools accept a `user_id` argument — identity is bound server-side from the validated Bearer token.

## Tech Stack

- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2.0, SQLite (`WAL`, `foreign_keys=ON`, 5 versioned migrations), Pydantic v2
- **MCP**: Official Python MCP SDK (`mcp==2.4.1`, Streamable HTTP transport)
- **AI Agent**: Groq API (`openai/gpt-oss-120b`, configurable via `GROQ_MODEL`)
- **Frontend**: Next.js 16 (App Router, Turbopack), React, TypeScript strict, Tailwind CSS, BFF `HttpOnly` cookies
- **Dataset**: 120 restaurants, 3,000 dishes, 40 sample intents (`dataset/raw/extracted/twiggy_genie_v1/`)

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

## Verification & Evaluation

```powershell
# Backend test suite (120/120 passing)
cd twiggy-genie\backend
.venv\Scripts\python.exe -m pytest tests -q

# 32-scenario deterministic evaluation (32/32 passing)
.venv\Scripts\python.exe -m evaluation.run_evaluation

# 26-scenario external HTTP MCP evaluation (26/26 passing against live server)
cd ..\examples\external_mcp_client
..\..\backend\.venv\Scripts\python.exe eval_external_mcp.py
```

## Submission Package & Guides

- [submission/](submission/) — Concise judge-ready package (`PROJECT_OVERVIEW.md`, `PROBLEM_AND_SOLUTION.md`, `TECHNICAL_ARCHITECTURE.md`, `MCP_TOOL_CATALOG.md`, `DEMO_SCRIPT.md`, `KNOWN_LIMITATIONS.md`, `VIDEO_STORYBOARD.md`)
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — 3–5 minute reproducible judge-day script with offline fallback
- [VIDEO_STORYBOARD.md](VIDEO_STORYBOARD.md) — 2–3 minute competition video storyboard
- [FINAL_SUBMISSION_REPORT.md](FINAL_SUBMISSION_REPORT.md) · [FINAL_SUBMISSION_CHECKLIST.md](FINAL_SUBMISSION_CHECKLIST.md)
- [docs/MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md) · [docs/MCP_EXTERNAL_CLIENTS.md](docs/MCP_EXTERNAL_CLIENTS.md)
- [OBSERVABILITY_ARCHITECTURE.md](OBSERVABILITY_ARCHITECTURE.md) · [COMMERCE_ARCHITECTURE.md](COMMERCE_ARCHITECTURE.md) · [DEPLOYMENT_READINESS.md](DEPLOYMENT_READINESS.md)

## Simulation & Deployment Disclosures

- **Simulated data**: Inventory counts, delivery ETAs, rider locations, and order tracking lifecycle are simulated — Twiggy Genie does **not** connect to live restaurant POS systems or GPS delivery networks.
- **Docker status**: `Dockerfile`s, `entrypoint.py`, and `docker-compose.yml` passed static inspection, but runtime Docker verification is **BLOCKED** in this environment because `com.docker.service` is stopped.
- **MCP Inspector**: Not executed interactively in this environment; protocol compatibility was verified over live HTTP using standalone pure-HTTP client processes.
