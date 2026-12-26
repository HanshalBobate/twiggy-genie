# Twiggy Genie — India AI Open Round 2 Submission

## 1. Project Overview
**Twiggy Genie** (*"Your food. Your rules. Your Genie."*) is an AI-powered food ordering platform and personal food concierge built for the India AI Open Round 2 competition.

## 2. Architecture & Technology Stack
- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2.0, SQLite (`120` restaurants, `3,000` dishes, `40` sample intents)
- **Remote MCP Server**: Official Python MCP SDK (`mcp==2.4.1`, `MCPServer` over Streamable HTTP at `/mcp/`)
- **AI Agent**: Groq API (`openai/gpt-oss-120b`) + `MCPToolExecutor` + SSE streaming (`POST /api/chat`)
- **Frontend**: Next.js 16 (App Router), React, TypeScript (strict), Tailwind CSS, Lucide icons, BFF `HttpOnly` cookie auth

## 3. Eight MCP Tools
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

## 4. Authentication & Guardrails
- **Auth**: Argon2 password hashing (`argon2-cffi`), SHA-256 hashed bearer tokens with expiration, and `/api/eval/token` for competition evaluation.
- **Guardrails**: Server-side enforcement of `veg`, `jain`, `eggetarian`, and `nonveg` diets, allergen blocking, user budget limits, single-use 5-minute `confirmation_id` snapshots, ₹2,000 high-value confirmation, and prompt-injection defense.

## 5. Evaluation & Test Results
- **Backend Pytest**: `20 passed`
- **Evaluation Suite (`backend/evaluation/run_evaluation.py`)**: `32/32 passed (100.0%)` in `deterministic_backend` mode
- **Live Groq (`openai/gpt-oss-120b`)**: Verified (`905 ms`, `78 tokens`)
- **Frontend (`tsc --noEmit` & `next build`)**: `0 errors`, all 11 routes compiled

## 6. Deployment Status
- Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`) and `docker-compose.yml` with persistent SQLite volume (`twiggy_data`) are provided. Not deployed to a remote cloud host in this local environment.
