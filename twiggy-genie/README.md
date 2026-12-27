# Twiggy Genie

**Food ordering shouldn't be trapped inside an app.**

Twiggy Genie lets AI assistants discover restaurants, explore menus, build carts, preview orders, place confirmed orders, and track deliveries through the **Model Context Protocol (MCP)**.

One commerce backend. Eight MCP tools. Multiple AI assistants. No website dependency.

*Built for India AI Open Round 2.*

![Twiggy Genie Architecture](docs/architecture/system_architecture.svg)

---

## Visual Preview & Architecture Flows

| Hero Experience | North Indian Discovery | South Indian Discovery | Street Chaat |
| :---: | :---: | :---: | :---: |
| ![Hero](frontend/public/images/hero-feast.jpg) | ![North Indian](frontend/public/images/cuisine-north-indian.jpg) | ![South Indian](frontend/public/images/cuisine-south-indian.jpg) | ![Chaat](frontend/public/images/cuisine-street-chaat.jpg) |

### 1. Deterministic Fast-Path + Local RAG vs. Live Groq LLM

```mermaid
flowchart TD
    U[User Message / Groq Whisper Voice] --> FP{Fast-Path Router<br/>fast_path.py}
    FP -->|Exact intent<br/>e.g. 'What is available', 'View cart', 'Order X from Y', 'Yes'| MCP[Real Streamable HTTP /mcp]
    FP -->|Complex / Ambiguous / Hinglish| GKP[GroqKeyPool<br/>Multi-Key Failover + Cooldowns]
    GKP -->|Tool Calls max 2 searches| MCP
    MCP --> GR[Server Guardrails<br/>Diet · Allergens · Budget · Hours · Confirmation ID]
    GR -->|isError: true| BLOCK[Blocked Safely · 0 Mutations]
    GR -->|Valid| OK[Cart / Order / Live SSE Tracking]
    MCP --> OBS[Observability + /admin Savings Stats]
```

### 2. Order Confirmation & Guardrail Lifecycle

```mermaid
sequenceDiagram
    participant C as User / External MCP Client
    participant S as Twiggy Genie /mcp
    participant DB as SQLite (WAL + FK)

    C->>S: add_to_cart(dish_id, qty)
    S->>DB: Check open hours, single-restaurant, diet, allergens (fail-closed), budget (+₹40 fee)
    alt Violates guardrail
        S-->>C: CallToolResult(isError=true)
    else Safe
        S-->>C: Updated Cart
    end
    C->>S: preview_order()
    S->>DB: Save OrderConfirmation (5-min TTL + cart_snapshot_hash)
    S-->>C: confirmation_id + exact total + simulated ETA
    C->>S: place_order(confirmation_id, confirm_high_value?)
    S->>DB: Verify owner, TTL, single-use, hash, >₹2,000 gate, atomic stock reserve
    S-->>C: Order PLACED (streams live via SSE)
```

---

## Bonus & Good-to-Have Features Implemented

| Area | Feature | Details |
| :--- | :--- | :--- |
| **Voice (Bonus)** | Server-side STT + Toggleable TTS | `POST /api/voice/transcribe` via **Groq Whisper (`whisper-large-v3-turbo`)** with `GroqKeyPool` failover — works in **Brave, Chrome, Firefox, Edge, and Safari**. Press speaker button again to stop TTS midway. |
| **Hinglish (Bonus)** | Hindi/Hinglish understanding | Handles `"kuch teekha veg dikhao"`, `"moongfali"`, `"haan ji"`, and Devanagari allergen terms (`मूंगफली`, `तिल`). |
| **Group Orders (Bonus)** | Shared-link ordering | `/group` and `/group/[code]` allow friends to join with participant tokens and add items together. |
| **Contextual Picks (Bonus)** | Time-of-day & weather suggestions | City-locked suggestions via `GET /api/recommendations/contextual` matching meal period and local weather when available. |
| **Fast-Path + Local RAG** | Zero-token routing | Deterministic router handles common intents through `/mcp` with **0 Groq tokens**; `/admin` displays live API calls saved vs traditional LLM calls. |
| **G1 Streaming + Trace** | Readable Markdown & tool traces | XSS-safe `MarkdownText.tsx` renderer (tables, lists, code, links), fun Genie processing labels, rotating status lines, and floating autofill pills (`Autofill: “Place order”`). |
| **G2 Preference Memory** | Past-order awareness | Loads real `build_preference_insights` into chat system context when order history exists (never fabricates). |
| **G3 Live Tracking** | SSE order push + animated map | `GET /api/orders/{id}/stream` pushes live simulated lifecycle updates to chat & `/orders/[id]`. Includes stationary kitchen prep ring, non-decreasing route glide (`OUT_FOR_DELIVERY`), downloadable receipt, 3-part ratings (Delivery, Restaurant, App), and 5s Anime Wok Toss order celebration. |
| **Dynamic MCP Install** | Login-gated config export | `/#mcp` **Download MCP Config** mints a persisted 30-day token via `POST /api/auth/mcp-token`, derives the live deployment URL dynamically (`window.location.origin + /mcp`), and embeds the full 8-tool catalog. |
| **Resilience** | Multi-key `GroqKeyPool` + compressed context | Cooldown-aware key rotation across `GROQ_API_KEYS`, safe `tool_choice="none"` recovery on malformed tool calls, hard 2-search cap, and deterministic compression of older chat turns. |

---

## The Eight Mandatory MCP Tools

Endpoint: `POST /mcp` (and `/mcp/`, zero redirects) · Header: `Authorization: Bearer <TOKEN>` · Monetary values in integer `*_paise` (`100 paise = ₹1`).

| # | Tool | Purpose |
| :---: | :--- | :--- |
| 1 | `search_restaurants` | Filter restaurants by city, cuisine, rating, price band, ETA (`prep + distance`), and vegetarian availability (`has_vegetarian_options`, `is_vegetarian_only`, effective `is_open`, `open_hours`, `eta_is_simulated: true`). |
| 2 | `get_menu` | Retrieve restaurant details and dishes with structured `veg_type`, `jain_friendly`, `spice_level`, `allergens`, and `price_paise`. |
| 3 | `add_to_cart` | Add a dish to the authenticated user's cart (enforces open restaurant, opening hours, single-restaurant cart, diet, allergens, and budget). |
| 4 | `view_cart` | View the authenticated user's cart items and server-calculated subtotal. |
| 5 | `preview_order` | Re-validate guardrails, compute ₹40 delivery fee & simulated ETA, and issue a single-use 5-minute `confirmation_id`. |
| 6 | `place_order` | Atomically place an order using a valid `confirmation_id` (`confirm_high_value=true` required above `₹2,000`). |
| 7 | `track_order` | Track the simulated delivery lifecycle and status history of an owned order. |
| 8 | `cancel_order` | Cancel an eligible owned order (releases simulated inventory reservations). |

Zero tools accept a `user_id` argument — identity is bound server-side from the validated Bearer token. All **8/8** tools expose typed JSON `inputSchema` and formal typed `outputSchema`, returning native MCP `isError: true` on business-rule rejections.

---

## Obtaining an Evaluation Token (`POST /api/eval/token`)

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Bengaluru",
  "budget": 500
}
```

- **Response (`HTTP 201 Created`)**: `{ "token": "<generated-bearer-token>" }`
- Each call creates a **brand-new isolated user and profile** (`24h` expiry; default `120 req/min/IP`).
- Logged-in web users can also download a ready-to-use `twiggy-genie-mcp.json` (with a persisted 30-day token and full tool catalog) from `/#mcp`.

```bash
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
- **AI Agent**: Groq API (`openai/gpt-oss-120b` + `whisper-large-v3-turbo` STT, multi-key `GroqKeyPool`)
- **Frontend**: Next.js 16 (App Router, Turbopack), React, TypeScript strict, Tailwind CSS v4, BFF `HttpOnly` cookies, custom vector logo/favicon (`/logo-mark.svg`, `/icon.svg`, `/manifest.webmanifest`)
- **Dataset**: 120 restaurants, 3,000 dishes, 40 sample intents (`dataset/raw/extracted/twiggy_genie_v1/`)

---

## Verification & Evaluation Results

### 1. Backend Unit & Integration Tests (`pytest` — Freshly Executed)

| Suite | Passed | Failed | Warnings | Duration | Exit |
| :--- | ---: | ---: | ---: | ---: | :---: |
| `pytest tests --ignore=tests/competition_benchmark -q` | **201 / 201** | 0 | 29 *(Starlette 422/413 deprecation)* | `41.59s` | `0` |
| Competition benchmark suite *(Phase 28 baseline)* | **282 / 282** | 0 | — | `34.14s` | `0` |
| Real-HTTP MCP concurrency regression *(Phase 28)* | **135 / 135** | 0 | — | — | `0` |

### 2. Live Groq LLM Benchmark — **All 40/40 Official Intents** (`openai/gpt-oss-120b`)
- **Mode**: Real live Groq API (`GroqKeyPool` across 3 keys) + real Streamable HTTP `/mcp` (`evaluation/run_official_llm_eval.py`) against a disposable copy of SQLite (`official_llm_results_40.json`).
- **Scope**: **Complete 40 / 40 official intents** (`0` blocked by 429) — all 13 unique templates + 27 city/profile variants.

| Completed | Passed | Failed | Constraint Violations | Avg MCP Calls | Avg Latency | Total Tokens | Estimated Cost |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **40 / 40** | **39 / 40 (97.50%)** | `1` *(ID #10 strict text heuristic)* | **0** | `1.98` | `32,864.8 ms` *(incl. 429 failover waits)* | **`221,313`** | Unavailable *(`GROQ_INPUT_PRICE_PER_1M` / `GROQ_OUTPUT_PRICE_PER_1M` unset)* |

*Highlight:* Official intent **ID #9** (which failed in Phase 16 with `HTTP 400 tool_use_failed`) **passed cleanly** after the strict JSON retry & tool-recovery fixes.

### 3. Deterministic Integration Suites (No LLM)

| Suite | Scenarios | Task Success | Constraint Violations | Avg Latency |
| :--- | ---: | ---: | :---: | ---: |
| 32-scenario backend eval (`run_evaluation.py`) | **32** | **32 / 32 (100%)** | **0** | `108.56 ms` |
| 40 official intents deterministic MCP (`run_official_intents.py`) | **40** | **40 / 40 (100%)** | **0** | `252.55 ms` |
| 26-scenario external HTTP MCP (`eval_external_mcp.py`) | **26** | **26 / 26 (100%)** | **0** | `101.04 ms` |
| Prod opening-hours & REST/MCP parity | **8** | **8 / 8 (100%)** | **0** | — |

---

## Quick Start (Docker Self-Host)

```powershell
cd twiggy-genie
docker compose -f docker-compose.selfhost.yml up -d --build
# Open http://127.0.0.1:8080
```

## Quick Start (Local Dev — Disposable Demo DB)

```powershell
$proj = "twiggy-genie"
$demoDb = Join-Path $env:TEMP "twiggy_demo.db"
Copy-Item "$proj\twiggy_genie.db" $demoDb -Force
$env:DATABASE_URL = "sqlite:///" + ($demoDb -replace '\\','/')
cd "$proj\backend"
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

```powershell
cd twiggy-genie\frontend
$env:BACKEND_URL = "http://127.0.0.1:8000"
.\node_modules\.bin\next.cmd start -H 127.0.0.1 -p 3000
```

---

## Submission Package & Judge Guides

- [submission/WALKTHROUGH_CHEAT_SHEET.md](submission/WALKTHROUGH_CHEAT_SHEET.md) — Crisp answers to the 3 official walkthrough questions
- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture & module layout
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — 3–5 minute reproducible judge-day script
- [VIDEO_STORYBOARD.md](VIDEO_STORYBOARD.md) — 2–3 minute competition video storyboard
- [docs/MCP_INTEGRATION.md](docs/MCP_INTEGRATION.md) · [docs/MCP_EXTERNAL_CLIENTS.md](docs/MCP_EXTERNAL_CLIENTS.md)
- [instructions.md](instructions.md) — Self-hosting & Cloudflare Tunnel guide

## Security & Simulation Disclosures

- **Simulated data**: Inventory counts, delivery ETAs, rider locations, map routes, and order tracking lifecycle are simulated — Twiggy Genie does **not** connect to live restaurant POS systems or GPS delivery networks.
- **Admin dashboards**: `/admin/observability` and `/admin/operations` enforce strict backend RBAC (`require_admin`). `/admin` is an intentionally lightweight frontend-only demo gate (`admin` / `genie`) displaying **non-PII aggregate counts only** (zero emails, names, addresses, prompts, or secrets).
- **MCP authentication**: `/mcp` strictly rejects missing, invalid, or expired Bearer tokens with `401 Unauthorized`.

## AI Usage Log

| Stage | AI Tool / Model | How It Was Used | Human Verification |
| :--- | :--- | :--- | :--- |
| Architecture & initial UI scaffolding | Claude / Antigravity agentic coding | Scaffolded initial Next.js frontend routes, design system tokens, and FastAPI/SQLAlchemy boilerplate | Reviewed schemas, API contracts, and UI flows across desktop & mobile |
| Backend, MCP server & guardrails | Antigravity coding assistant | Implemented 8 MCP tools (`mcp==2.4.1`), deterministic diet/allergen/budget validators, confirmation flow, and pytest suites | Verified via `201/201` unit/integration tests, `282/282` benchmark tests, and `135/135` concurrency checks |
| Runtime ordering agent | Groq (`openai/gpt-oss-120b`) via `GroqKeyPool` | Multi-turn tool calling for natural-language/Hinglish requests with deterministic server guardrails and Fast-Path bypass | Verified via complete **40/40 live official intents** (`39/40 = 97.50%` pass, `0` constraint violations) |
| Voice transcription (STT) | Groq Whisper (`whisper-large-v3-turbo`) | Server-side audio transcription for cross-browser English/Hinglish voice input | Verified with endpoint tests and live browser mic workflow |
| Visual assets | AI image generation | Generated the 4 food showcase images in `frontend/public/images/`; vector brand logo/favicon crafted as SVG | Confirmed optimized local loading in production build & Docker |

