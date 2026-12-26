# Phase 17 — Remote Deployment Readiness (`PHASE17_REMOTE_DEPLOYMENT_READINESS.md`)

> **Status:** Ready for user-approved deployment. **No deployment performed** (per strict stop conditions). Docker remains out of scope.

## Recommended Hosting Provider: **Railway** (Single-Replica FastAPI + Persistent Volume)
- **Why Railway**: Native Python/FastAPI build (zero Docker needed), automatic public HTTPS TLS, simple persistent volume mounted at `/app/data` for SQLite, reliable restarts, clean environment variable UI, and ~\$5/mo Hobby plan (~3–5 minute deploy).
- **Backup alternative**: **Render Starter (\$7/mo) + Persistent Disk** *(do NOT use Render free tier — ephemeral disk wipes SQLite on restart!)*.

## Production Environment Variable Checklist
| Variable | Value / Source | Required |
| :--- | :--- | :---: |
| `DATABASE_URL` | `sqlite:////app/data/twiggy_genie.db` | **Yes** |
| `APP_ENV` | `production` | **Yes** |
| `DEBUG` | `false` | **Yes** |
| `SECRET_KEY` | `<strong 64-char random secret>` | **Yes** |
| `GROQ_API_KEY` | `<your Groq API key>` | **Yes** |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | **Yes** |
| `MCP_SERVER_URL` | `https://<your-domain>/mcp` | **Yes** |
| `ENFORCE_OPEN_HOURS` | `true` *(default in code — never omit/weaken)* | **Yes** |
| `COOKIE_SECURE` | `true` *(frontend behind HTTPS)* | Frontend |
| `GROQ_INPUT_PRICE_PER_1M` / `GROQ_OUTPUT_PRICE_PER_1M` | Optional pricing for cost reporting | Optional |

## Startup & Migration Command
```bash
cd backend && python entrypoint.py && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```
`entrypoint.py` safely runs idempotent SQLite migrations `001`–`006` and seeds `120` restaurants / `3,000` dishes **only** when the persistent DB is empty.

## Verification Sequence (Run After User Deploys)
1. **Health**: `GET https://<your-domain>/api/health` → `200 {"status":"ok"}`.
2. **Eval token**: `POST https://<your-domain>/api/eval/token` with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}` → `201 {"token":"..."}`.
3. **MCP direct path**: `POST https://<your-domain>/mcp` returns `200` (no `307` redirect) and discovers exact 8 tools.
4. **Remote external client**:
   ```powershell
   $env:TWIGGY_BASE_URL = "https://<your-domain>"
   python examples\external_mcp_client\eval_external_mcp.py
   ```
5. **Restart persistence**: Place 1 test order, restart service, confirm order still exists on `/app/data/twiggy_genie.db`.

## Backup & Recovery
- Snapshot `/app/data/twiggy_genie.db` (and `-wal`/`-shm` when live, or via SQLite `.backup` API) before any schema update.
- Restore by stopping the app, replacing `/app/data/twiggy_genie.db` from backup, and restarting.
