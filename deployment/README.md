# Twiggy Genie — Portable Docker Deployment Package

Everything you need to self-host **Twiggy Genie** (FastAPI REST API, Remote MCP `/mcp` server, Next.js 16 web app, and persistent SQLite database with automatic 120-restaurant / 3,000-dish seeding) using Docker.

- **Public GitHub Repo:** `https://github.com/HanshalBobate/twiggy-genie`
- **Tracked Branch:** `main`
- **Default Ports:** Frontend `127.0.0.1:3000` · Backend/MCP `127.0.0.1:8000` · Optional Proxy `127.0.0.1:8080`

---

## Quick Start (5 Steps)

### 1. Prerequisites
- **Docker Engine** + **Docker Compose v2** (`docker compose version`)
- **git** and **curl**

### 2. Verify `.env` Is Present
This private bundle includes a ready-to-use `.env` file (never commit or share it publicly):
```bash
ls -la .env
chmod 600 .env
```
If `.env` is missing, copy `.env.example` to `.env` and fill in `SECRET_KEY` and `GROQ_API_KEY`.

### 3. Deploy
```bash
chmod +x scripts/*.sh
./scripts/deploy.sh
```
This script automatically:
1. Queries GitHub for the latest `main` commit SHA (or pass an explicit SHA: `./scripts/deploy.sh <commit-sha>`).
2. Checks out that exact commit into `.build/src/`.
3. Builds immutable SHA-tagged images (`twiggy-genie-backend:<sha>` and `twiggy-genie-frontend:<sha>`) with `BUILD_COMMIT_SHA` embedded in OCI labels, `APP_COMMIT_SHA`, and `/app/BUILD_COMMIT`.
4. Starts both containers as **non-root users** (`appuser` uid `10001` / `node` uid `1000`) with `no-new-privileges` and `cap_drop: ALL`.
5. Initializes migrations and seeds the 120 restaurants & 3,000 dishes into the persistent Docker volume `twiggy_genie_data` (`/app/data/twiggy_genie.db`).
6. Waits for health checks and verifies both running containers match the expected Git commit SHA.

### 4. Verify It's Running
```bash
curl -s http://127.0.0.1:8000/api/health       # {"status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3000/   # 200
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:8000/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'   # 401 (auth enforced)
```

### 5. Check for Updates & Update Safely
```bash
# Check GitHub main vs currently deployed container SHA (read-only)
./scripts/check_updates.sh

# Update safely (creates online DB backup, builds new images BEFORE replacing,
# preserves persistent volume & .env, and rolls back automatically on failure)
./scripts/update.sh
```
Defaults in `.env`:
- `CHECK_UPDATES=true`
- `AUTO_UPDATE=false` *(updates never deploy automatically unless you change this to `true` and schedule `./scripts/update.sh --auto` via cron)*

Optional daily update-check cron (notify-only, never auto-deploys):
```cron
0 6 * * * cd /path/to/deployment && ./scripts/check_updates.sh >> .state/check_updates.log 2>&1
```

---

## Architecture

```text
Internet / Reverse Proxy / Cloudflare Tunnel (HTTPS)
                     │
       ┌─────────────┴─────────────┐
       │   Optional Caddy :8080    │  (--profile proxy)
       │  /mcp, /api/* -> backend  │
       │  /, /api/auth/* -> front  │
       └─────────────┬─────────────┘
          ┌──────────┴──────────┐
          │   twiggy_genie_net  │
          ▼                     ▼
   ┌──────────────┐      ┌──────────────┐
   │   frontend   │      │   backend    │
   │  Next.js 16  │─────▶│   FastAPI    │
   │  USER node   │      │  USER 10001  │
   │    :3000     │      │    :8000     │
   └──────────────┘      └──────┬───────┘
                                │
                       ┌────────▼────────┐
                       │ twiggy_genie_   │
                       │ data (/app/data)│
                       │ SQLite WAL DB   │
                       └─────────────────┘
```

- **Backend** serves REST `/api/*`, `POST /api/eval/token`, and Streamable HTTP **`POST /mcp`** (`8/8` tools, `8/8` `outputSchema`, native `isError: true`).
- **Frontend** connects to `http://backend:8000` over Docker networking and uses `HttpOnly` cookie BFF routes.
- **Database** lives exclusively in the named Docker volume `twiggy_genie_data` mounted at `/app/data`. Never overwritten by updates or container recreation.
- **No SQLite over HTTP** — `/app/data` is never mounted in frontend or Caddy.

---

## Public HTTPS Setup

### Option A — Cloudflare Tunnel (Recommended, No Open Firewall Ports)

**Temporary URL (Quick Tunnel, no account required):**
```bash
./scripts/deploy.sh --profile proxy --profile quick-tunnel
docker logs -f twiggy-genie-quick-tunnel
```
Find the `https://*.trycloudflare.com` URL in logs.
- Web App: `https://<tunnel-url>`
- Remote MCP: `https://<tunnel-url>/mcp`

**Permanent Custom Domain (Named Tunnel):**
1. Create a tunnel in Cloudflare Zero Trust Dashboard → **Networks → Tunnels**.
2. Point your public hostname (e.g., `twiggy.example.com`) to `HTTP` → `caddy:8080`.
3. Add `CLOUDFLARE_TUNNEL_TOKEN=<token>` to `.env`.
4. Run:
   ```bash
   ./scripts/deploy.sh --profile proxy --profile named-tunnel
   ```

### Option B — Nginx / Host Reverse Proxy with TLS
Forward HTTPS traffic to `http://127.0.0.1:8080` (with `--profile proxy` running) and disable buffering on `/mcp`:
```nginx
location /mcp {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_read_timeout 300s;
}

location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

*(Note: Caddy trusts `X-Forwarded-Proto: https` from private ranges, so session cookies automatically become `Secure` over HTTPS while still working on `http://127.0.0.1:8080`.)*

---

## Database Backup & Restore

```bash
# Consistent online backup (safe while app is running)
./scripts/backup_db.sh

# Restore from a backup (takes safety backup first, preserves volume)
./scripts/restore_db.sh backups/twiggy_genie_YYYYMMDDTHHMMSSZ.db
```

**Never run `docker compose down -v` or `docker volume rm twiggy_genie_data`** unless you intentionally want to wipe all users and orders.

---

## Security Notes
- `.env` is kept **outside** both Docker build contexts and is blocked by `.dockerignore` and `.gitignore`.
- No secrets are passed as Docker `ARG`s or baked into image layers (only the public `BUILD_COMMIT_SHA`).
- Both containers run as **non-root** with `no-new-privileges:true` and `cap_drop: ALL`.
- Ports bind to `127.0.0.1` by default so public traffic enters only via your reverse proxy / Cloudflare Tunnel.
- Admin routes (`/api/admin/*`) require an authenticated admin user account.
- **Note on Groq rate limits:** If you hit Groq's daily request limit, upgrade/rotate `GROQ_API_KEY` in `.env` and restart backend (`docker compose --env-file .env up -d backend`). If the deployed GitHub commit includes `GroqKeyPool`, you can also set comma-separated `GROQ_API_KEYS=key1,key2,...` for automatic failover.
