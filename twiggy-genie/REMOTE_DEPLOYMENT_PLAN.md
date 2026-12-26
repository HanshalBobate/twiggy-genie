# Remote Deployment Plan (`REMOTE_DEPLOYMENT_PLAN.md`)

> **Status:** Plan prepared. **No deployment has been performed** (awaiting user approval). Docker remains out of scope for local execution.

A localhost-only server (`127.0.0.1:8000`) **cannot** be reached by the competition's hidden remote evaluator. The FastAPI backend (which mounts `/mcp` and `/api/eval/token`) must be deployed behind **public HTTPS** with a **persistent disk** for SQLite.

## Provider Comparison (FastAPI + Persistent SQLite)

| Provider | Persistent Disk (SQLite) | HTTPS | FastAPI Support | Env Vars | Free / Low-Cost Tier | Deploy Speed | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :--- |
| **Railway** *(Recommended)* | **Yes** (Volume at `/app/data`) | Auto TLS | Native (Nixpacks / Procfile) | Yes | \$5/mo Hobby trial/plan | **Fast (~3–5m)** | Easiest persistent volume + custom HTTPS domain, clean restarts |
| **Render** | Yes (Persistent Disk, paid) | Auto TLS | Native Python service | Yes | Free tier is **ephemeral**; Starter ~\$7/mo + disk | Fast (~5m) | Do **not** use free tier for SQLite (wipes on restart) |
| **Fly.io** | Yes (`fly volumes`) | Auto TLS | Native | Yes | Pay-as-you-go (~free small allowances) | Med (~8m) | Great latency; requires `flyctl` |
| **Linux VPS (DO / Hetzner / EC2)** | Local SSD | Caddy / Nginx + Let's Encrypt | `systemd` + `uvicorn` | `.env` | ~\$4–6/mo | Med (~15m) | Full control, zero sleep/cold starts |

## Recommended Architecture (Minimum Viable for Hidden Evaluator)
- **Single-replica FastAPI backend** on **Railway** (or **Render Starter + Disk**).
- Mount persistent volume at **`/app/data`**.
- **Required environment variables**:
  - `DATABASE_URL=sqlite:////app/data/twiggy_genie.db`
  - `APP_ENV=production`
  - `DEBUG=false`
  - `SECRET_KEY=<strong-random-64-char-hex>`
  - `GROQ_API_KEY=<your-groq-key>`
  - `GROQ_MODEL=openai/gpt-oss-120b`
  - `MCP_SERVER_URL=https://<your-domain>/mcp`
  - `ENFORCE_OPEN_HOURS=true` *(default in code — never silently bypassed!)*
- **Start command (no Docker needed)**:
  ```bash
  cd backend && python entrypoint.py && uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
  *(Note: `entrypoint.py` runs idempotent migrations `001`–`006` and seeds `120` restaurants / `3,000` dishes only when the persistent DB is empty.)*

## Post-Deploy Verification Checklist (Run Against `https://<your-domain>`)
1. `GET https://<your-domain>/api/health` → `200 {"status":"ok"}`.
2. `POST https://<your-domain>/api/eval/token` with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}` → `201 {"token":"..."}`.
3. Confirm `POST https://<your-domain>/mcp` returns `200` directly (**no `307` redirect**).
4. Run `TWIGGY_BASE_URL=https://<your-domain> python examples/external_mcp_client/eval_external_mcp.py` — verify all 8 tools, auth, isolation, and error semantics.
5. Restart the service and verify an existing user/order persists on `/app/data/twiggy_genie.db`.
6. Check host logs contain zero bearer tokens or `GROQ_API_KEY`.

## Important Time-of-Day Note for Hidden Evaluators
Because `ENFORCE_OPEN_HOURS=true` is enabled by default in `Asia/Kolkata`, restaurants with `10:00-23:00` (108 restaurants) and `18:00-02:00` (12 restaurants) are genuinely closed between `02:00` and `10:00 IST`. Never silently disable the check; communicate this clearly in submission notes.
