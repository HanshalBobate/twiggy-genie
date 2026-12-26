# Phase 18 — Deployment Guide (`PHASE18_DEPLOYMENT_GUIDE.md`)

> **No deployment has been performed.** Do not deploy until you explicitly approve and supply production secrets.

## Architecture Requirements
- **FastAPI backend** serving `POST /api/eval/token`, `/api/*`, and remote Streamable HTTP **`POST /mcp`** (no `307` redirect).
- **Persistent disk** mounted at **`/app/data`** for SQLite (`DATABASE_URL=sqlite:////app/data/twiggy_genie.db`, `WAL` + `busy_timeout=5000` + `foreign_keys=ON`). **Never use an ephemeral filesystem.**
- **Public HTTPS TLS** terminating cleanly at the platform proxy.

## Recommended Provider: Railway (Single-Replica Python + Persistent Volume)
1. Create a Railway project from `HanshalBobate/twiggy-genie` (branch `main`).
2. Set **Root Directory** to `twiggy-genie/backend` (note: keep dataset path accessible — or deploy from `twiggy-genie` root using `cd backend && python entrypoint.py && uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - *Tip*: If deploying from repo root without Docker, `backend/entrypoint.py` looks for `backend/dataset/twiggy_genie_v1` — verify the dataset copy step or pass a pre-seeded `/app/data/twiggy_genie.db` snapshot.
3. Attach a **Persistent Volume** mounted at **`/app/data`**.
4. Configure **Environment Variables** (placeholders only — never commit values):
   ```text
   DATABASE_URL=sqlite:////app/data/twiggy_genie.db
   APP_ENV=production
   DEBUG=false
   SECRET_KEY=<generate 64-char random hex>
   GROQ_API_KEY=<your Groq key>
   GROQ_MODEL=openai/gpt-oss-120b
   MCP_SERVER_URL=https://<your-domain>/mcp
   ENFORCE_OPEN_HOURS=true
   ```
5. Health check path: **`/api/health`** (expected `200 {"status":"ok"}`).
6. Keep replicas = **`1`** (SQLite is single-writer; migrate to PostgreSQL only if horizontal scaling is ever required).

## Limitations & Time-of-Day Behavior
- `ENFORCE_OPEN_HOURS=true` is enabled by default using `Asia/Kolkata` (`10:00-23:00` and `18:00-02:00` windows). Between `02:00` and `10:00 IST`, restaurants are closed by policy and reject orders with `HTTP 400` / MCP `isError=true`.
- Backup `/app/data/twiggy_genie.db` via SQLite `.backup` API before schema migrations.
