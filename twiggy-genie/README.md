# Twiggy Genie — Phase 1: Foundation & Backend

AI-powered food ordering platform built for the **India AI Open Round 2** competition.

## Tech Stack

- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2.0, SQLite, Pydantic v2
- **Security**: Argon2 password hashing (`argon2-cffi`), SHA-256 hashed bearer tokens with expiration
- **Testing**: Pytest, FastAPI `TestClient`
- **Planned (Phase 2+)**: Official Python MCP SDK, Groq API AI agent, Next.js + TypeScript + Tailwind CSS frontend

## Folder Structure

```text
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── api/
│   │   ├── services/
│   │   ├── auth/
│   │   ├── guardrails/
│   │   ├── mcp/
│   │   └── agent/
│   ├── tests/
│   └── requirements.txt
├── frontend/          # Reserved for Phase 2+
├── dataset/
│   ├── raw/           # Official zip & extracted files
│   └── processed/     # Import reports
├── evaluations/
├── scripts/
│   └── import_dataset.py
├── .env.example
├── .gitignore
├── README.md
└── ARCHITECTURE.md
```

## Setup (Windows PowerShell)

1. **Create and activate virtual environment**:
   ```powershell
   cd twiggy-genie\backend
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Configure environment**:
   Copy `.env.example` to `.env` in `twiggy-genie/` and adjust values as needed.

3. **Import the official dataset**:
   ```powershell
   cd twiggy-genie
   backend\.venv\Scripts\python.exe scripts\import_dataset.py
   ```
   This initializes `twiggy_genie.db`, imports 120 restaurants and 3,000 dishes, and writes `dataset/processed/import_report.json`.

4. **Start the backend**:
   ```powershell
   cd twiggy-genie\backend
   .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## API Endpoints

- `GET /api/health` — Health check (`{"status": "ok"}`)
- `POST /api/auth/signup` — Register a new user and profile, returns bearer token
- `POST /api/auth/login` — Authenticate user, returns bearer token
- `GET /api/auth/me` — Get current authenticated user and profile
- `POST /api/eval/token` — Competition endpoint: creates a fresh user + profile and returns `{"token": "..."}`
- `GET /api/restaurants` — Paginated, sortable restaurant discovery with `city`, `cuisine`, `min_rating`, `max_eta_minutes`, `price_band`, `is_open`, `veg_available`, `user_lat`, `user_lng`
- `GET /api/restaurants/{restaurant_id}` — Single restaurant details
- `GET /api/restaurants/{restaurant_id}/menu` — Paginated menu with `veg_type`, `jain_friendly`, `min_price_paise`, `max_price_paise`, `min_rating` filters
- `GET /api/dishes` — Paginated dish search across restaurants
- `GET /api/cart` — Get authenticated user's cart
- `POST /api/cart/items` — Add dish to cart (enforces open restaurant, single-restaurant cart, diet, allergen, budget)
- `PATCH /api/cart/items/{item_id}` — Update cart item quantity
- `DELETE /api/cart/items/{item_id}` — Remove cart item
- `DELETE /api/cart` — Clear cart
- `POST /api/orders/preview` — Validate cart, calculate fees & ETA, and issue single-use 5-minute `confirmation_id`
- `POST /api/orders/place` — Atomically place order using `confirmation_id`
- `GET /api/orders` — List user's orders
- `GET /api/orders/{order_id}` — Get order details
- `GET /api/orders/{order_id}/track` — Track order status, history, and restaurant details
- `POST /api/orders/{order_id}/cancel` — Cancel eligible order (`PLACED`, `ACCEPTED`, `PREPARING`)

## Running Tests

```powershell
cd twiggy-genie\backend
.venv\Scripts\python.exe -m pytest tests -v
```

## Remote MCP Server (`/mcp`)

- **SDK**: Official Python MCP SDK (`mcp==2.4.1`, `MCPServer` over Streamable HTTP)
- **Endpoint**: `http://127.0.0.1:8000/mcp/`
- **Authentication**: `Authorization: Bearer <token>` (generated via `POST /api/eval/token` or `/api/auth/login`)
- **Tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

### MCP Inspector Setup

1. Generate a test token:
   ```powershell
   Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanuts"],"city":"Nagpur","budget":500}'
   ```
2. Launch MCP Inspector (`npx @modelcontextprotocol/inspector`) with:
   - **Transport**: `Streamable HTTP`
   - **URL**: `http://127.0.0.1:8000/mcp/`
   - **Header**: `Authorization: Bearer <token>`

## Genie AI Agent (`/api/chat`)

- **LLM**: Groq API (`llama-3.3-70b-versatile` via `GROQ_MODEL`)
- **MCP Integration**: `MCPToolExecutor` connects to `/mcp/` over Streamable HTTP with the user's Bearer token
- **Endpoints**:
  - `POST /api/chat` (supports `stream: true` for SSE events)
  - `GET /api/chat/sessions`
  - `GET /api/chat/sessions/{session_id}`
  - `DELETE /api/chat/sessions/{session_id}`

## Frontend Web Application (`frontend/`)

- **Framework**: Next.js 16 (App Router), React, TypeScript (strict), Tailwind CSS, Lucide icons
- **Auth Strategy**: BFF `HttpOnly`, `SameSite=Lax` cookie (`tg_token`) via `/api/auth/*` and `/api/proxy/[...path]` (no tokens in `localStorage`)
- **Routes**: `/`, `/login`, `/signup`, `/chat`, `/orders`, `/orders/[id]`, `/profile`
- **Run Frontend**:
  ```powershell
  cd twiggy-genie\frontend
  npm run dev
  ```
- **Production Build**:
  ```powershell
  cd twiggy-genie\frontend
  npm run typecheck
  npm run build
  ```

## Current Status & Limitations

- **Implemented**: Phases 1–5 (Backend Foundation, Commerce Engine, Remote MCP Server, Groq Genie Agent with `openai/gpt-oss-120b`, and Responsive Next.js Web Application).
- **Notes**: `GROQ_API_KEY` must be set in `.env` for live Groq LLM calls.
