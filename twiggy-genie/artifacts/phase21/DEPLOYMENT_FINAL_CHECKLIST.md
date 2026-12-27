# Phase 21 Deployment Final Checklist (`DEPLOYMENT_FINAL_CHECKLIST.md`)

> **No deployment has been performed.** Use this checklist when you approve public deployment.

## Architecture Check (Single Source of Truth)
| Requirement | Setting / Value | Verified in Config / Guide |
| :--- | :--- | :---: |
| **Persistent SQLite volume** | Mount at `/app/data`; `DATABASE_URL=sqlite:////app/data/twiggy_genie.db` (`WAL`, `busy_timeout=5000`, `foreign_keys=ON`) | YES (`PHASE18_DEPLOYMENT_GUIDE.md`) |
| **Single backend replica** | `replicas = 1` (SQLite is single-writer; do not scale horizontally on SQLite) | YES |
| **Production secrets** | Strong 64-char random `SECRET_KEY`; `GROQ_API_KEY` via host secrets manager; never committed | YES (`.env.example` placeholders only; `SECRET_HITS=0`) |
| **Debug disabled** | `APP_ENV=production`, `DEBUG=false` *(must override `config.py` dev default `True`!)* | YES |
| **Opening-hours enforcement** | `ENFORCE_OPEN_HOURS=true` *(default `True` in `config.py`; set explicitly too)* | YES |
| **Frontend → Backend URL** | `BACKEND_URL=https://<backend-domain>` (server-only env var used by BFF proxy routes) | YES |
| **TLS / HTTPS** | Platform-managed HTTPS certificate on both backend & frontend (`COOKIE_SECURE=true` auto-triggered on HTTPS / `x-forwarded-proto: https`) | YES |
| **Exact public `/mcp` path** | `POST https://<backend-domain>/mcp` (`_MCPExactPathMiddleware` prevents `307` redirect) | YES |
| **Health check** | `GET /api/health` → `200 {"status":"ok"}` | YES |
| **Restart & DB recovery** | Verify `/app/data/twiggy_genie.db` survives container restart; back up with SQLite `.backup` API before migrations | YES (documented) |
| **Dataset bootstrap** | Ensure `backend/entrypoint.py` has access to dataset (`restaurants.json`, `dishes.json`) or start from seeded `/app/data/twiggy_genie.db` snapshot (`120` restaurants, `3,000` dishes) | Verify during deploy |

## Exact Post-Deploy Smoke Commands
```powershell
# 1. Health check
curl.exe -sS https://<backend-domain>/api/health

# 2. Full independent remote HTTPS MCP validation (18 checks, zero local fallback)
cd twiggy-genie
backend\.venv\Scripts\python.exe scripts\validate_remote_mcp.py --base-url https://<backend-domain>
```

## Important Time-of-Day Disclosure
- With `ENFORCE_OPEN_HOURS=true` (`Asia/Kolkata`), restaurants with `10:00-23:00` and `18:00-02:00` windows are **all closed between `02:00` and `10:00 IST`** and will reject orders with `HTTP 400` / MCP `isError=true`. Document this clearly if a judge tests during early morning IST.
