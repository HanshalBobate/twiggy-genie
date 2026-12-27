# Twiggy Genie — Self-Hosting Guide (Single Container + Cloudflare Tunnel)

This guide runs the **entire Twiggy Genie stack** (Next.js frontend, FastAPI backend, Remote MCP `/mcp` server, SQLite database with automatic 120-restaurant / 3,000-dish seeding, and Caddy reverse proxy) inside **one single Docker container** on `http://127.0.0.1:8080`, then exposes it publicly over HTTPS via **Cloudflare Tunnel**.

---

## Architecture (Single Container, Single Public URL)

Everything is served behind one origin (`https://<your-tunnel-domain>`):

| Public Path | Internal Target | Purpose |
| :--- | :--- | :--- |
| `/mcp`, `/mcp/*` | FastAPI (`127.0.0.1:8000`) | Remote MCP Streamable HTTP endpoint (unbuffered) |
| `/api/eval/token` | FastAPI (`127.0.0.1:8000`) | Mints isolated Bearer tokens for MCP evaluators |
| `/api/health` | FastAPI (`127.0.0.1:8000`) | Health check (`200 {"status":"ok"}`) |
| `/api/auth/login`, `/api/auth/signup`, `/api/auth/logout`, `/api/proxy/*` | Next.js (`127.0.0.1:3000`) | Web UI session cookies + authenticated BFF proxy |
| `/api/*`, `/docs`, `/redoc`, `/openapi.json` | FastAPI (`127.0.0.1:8000`) | Direct REST API & OpenAPI documentation |
| `/` and all UI pages | Next.js (`127.0.0.1:3000`) | Web app UI (`/`, `/chat`, `/login`, `/signup`, `/orders`, `/profile`, `/admin/*`) |

Key security & persistence details:
- Port `8080` is bound to `127.0.0.1` only (not exposed directly to your LAN/router).
- SQLite data persists in the Docker volume `twiggy_selfhost_data` mounted at `/app/data/twiggy_genie.db`.
- On first startup, `entrypoint.py` runs schema migrations and seeds the 120 restaurants and 3,000 dishes automatically. On restarts, existing data is preserved without re-seeding.
- Caddy trusts `X-Forwarded-Proto: https` from Cloudflare Tunnel so session cookies are automatically marked `Secure` over HTTPS while still working on plain `http://127.0.0.1:8080`.
- Single `uvicorn` worker is intentionally used to prevent SQLite write contention.

---

## Prerequisites

1. **Docker Desktop** installed and running.
2. **Environment file** at `twiggy-genie/.env` with at least:
   ```env
   SECRET_KEY=<strong-random-32+-char-string>
   GROQ_API_KEY=<your-primary-groq-api-key>
   # Optional: comma-separated backup keys for automatic failover on 429 / 401 / 403 / 5xx
   GROQ_API_KEYS=<backup-key-1>,<backup-key-2>
   GROQ_KEY_COOLDOWN_SECONDS=900
   GROQ_MODEL=openai/gpt-oss-120b
   ```
   Generate a strong `SECRET_KEY`:
   - PowerShell:
     ```powershell
     -join ((1..32) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) })
     ```
   - macOS / Linux / Git Bash:
     ```bash
     openssl rand -hex 32
     ```
   *(Never commit `.env` or share its values.)*

---

## Step 1 — Run the Single Container Locally

Open a terminal inside the `twiggy-genie/` folder:

```powershell
cd "twiggy-genie"
docker compose -f docker-compose.selfhost.yml up -d --build
```

Check status and logs:

```powershell
docker compose -f docker-compose.selfhost.yml ps
docker compose -f docker-compose.selfhost.yml logs -f twiggy-genie
```

Wait until status shows `(healthy)` and logs show:
- `[entrypoint] Seeded dataset: 120 restaurants, 3000 dishes` (or `already seeded` on restarts)
- `[selfhost] Backend healthy.`
- `[selfhost] Frontend ready.`

Verify locally:
- Web UI: `http://127.0.0.1:8080`
- Health check: `http://127.0.0.1:8080/api/health`
- API docs: `http://127.0.0.1:8080/docs`
- MCP endpoint: `http://127.0.0.1:8080/mcp` (expects Bearer token; returns `401` without one)

### Alternative: Plain `docker run` (without Compose)

```powershell
docker build -f Dockerfile.selfhost -t twiggy-genie-selfhost:latest .
docker volume create twiggy_selfhost_data
docker run -d --name twiggy-genie `
  -p 127.0.0.1:8080:8080 `
  --env-file .env `
  -e APP_ENV=production `
  -e DEBUG=false `
  -e DATABASE_URL=sqlite:////app/data/twiggy_genie.db `
  -v twiggy_selfhost_data:/app/data `
  --restart unless-stopped `
  twiggy-genie-selfhost:latest
```

---

## Step 2 — Expose Publicly with Cloudflare Tunnel

Choose **Option A** (fastest, no Cloudflare account needed) or **Option B** (permanent custom domain).

### Option A — Quick Tunnel (No Account, Temporary `*.trycloudflare.com` URL)

**Via Docker (no install needed):**
```powershell
docker compose -f docker-compose.selfhost.yml --profile quick-tunnel up -d
docker compose -f docker-compose.selfhost.yml logs -f cloudflared-quick
```
Look for a line like:
```text
https://random-words-here.trycloudflare.com
```
Your public URLs are:
- Web App: `https://random-words-here.trycloudflare.com`
- Remote MCP URL: `https://random-words-here.trycloudflare.com/mcp`
- Eval Token URL: `https://random-words-here.trycloudflare.com/api/eval/token`

> **Note:** Quick Tunnel URLs change every time the `cloudflared-quick` container restarts and are meant for demos/testing, not permanent production hosting.

**Via native `cloudflared` on Windows (if you prefer running it directly):**
1. Install: `winget install --id Cloudflare.cloudflared`
2. Run:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8080
   ```

---

### Option B — Named Tunnel (Permanent Custom Domain, Recommended for Submission)

1. Log in to the **Cloudflare Zero Trust Dashboard** (`https://one.dash.cloudflare.com/`).
2. Go to **Networks → Tunnels → Create a tunnel**.
3. Choose **Cloudflared**, give it a name (e.g. `twiggy-genie`), and save.
4. Copy the **tunnel token** shown in the install command (`eyJ...`).
5. Add a **Public Hostname**:
   - Subdomain: `twiggy` (or whatever you want)
   - Domain: your Cloudflare-managed domain (e.g. `example.com`)
   - Service Type: `HTTP`
   - URL: `twiggy-genie:8080` *(if using Docker)* or `127.0.0.1:8080` *(if running native `cloudflared` on Windows)*
6. Add the token to `twiggy-genie/.env` (keep it secret!):
   ```env
   CLOUDFLARE_TUNNEL_TOKEN=eyJ...
   ```
7. Start the stack with the named tunnel profile:
   ```powershell
   docker compose -f docker-compose.selfhost.yml --profile named-tunnel up -d
   ```
8. Your permanent public URLs are now live:
   - Web App: `https://twiggy.example.com`
   - Remote MCP URL: `https://twiggy.example.com/mcp`
   - Eval Token URL: `https://twiggy.example.com/api/eval/token`

---

## Step 3 — Verify Your Public HTTPS Endpoint

Replace `https://YOUR_TUNNEL_URL` below with your `trycloudflare.com` or custom domain URL.

### 1. Health Check
```powershell
curl.exe -s https://YOUR_TUNNEL_URL/api/health
```
Expected: `{"status":"ok"}`

### 2. Verify `/mcp` Requires Authentication
```powershell
curl.exe -s -o NUL -w "%{http_code}\n" -X POST https://YOUR_TUNNEL_URL/mcp `
  -H "Accept: application/json, text/event-stream" `
  -H "Content-Type: application/json" `
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```
Expected: `401`

### 3. Run the Standalone External MCP Client
```powershell
# Automatically mints an eval token via /api/eval/token and exercises /mcp end-to-end
.\backend\.venv\Scripts\python.exe .\examples\external_mcp_client\demo.py `
  --base-url "https://YOUR_TUNNEL_URL" `
  --dry-run
```
*(Or omit `--dry-run` to interactively confirm and place a simulated order.)*
Or check the web UI in a browser at `https://YOUR_TUNNEL_URL`, sign up, and test chat/cart/orders.

---

## Step 4 — Everyday Management

- **Stop everything (keeps database data):**
  ```powershell
  docker compose -f docker-compose.selfhost.yml --profile quick-tunnel --profile named-tunnel down
  ```
- **Restart after updating code:**
  ```powershell
  docker compose -f docker-compose.selfhost.yml up -d --build
  ```
- **Back up the SQLite database safely:**
  ```powershell
  docker compose -f docker-compose.selfhost.yml exec twiggy-genie `
    python -c "import sqlite3; src=sqlite3.connect('/app/data/twiggy_genie.db'); dst=sqlite3.connect('/app/data/backup.db'); src.backup(dst); dst.close(); src.close()"
  docker cp twiggy-genie:/app/data/backup.db ./twiggy_genie_backup.db
  ```
- **Wipe database and re-seed fresh (DESTRUCTIVE — deletes users/orders):**
  ```powershell
  docker compose -f docker-compose.selfhost.yml down -v
  ```

---

## Troubleshooting

| Problem | Fix |
| :--- | :--- |
| `ERROR: SECRET_KEY is required when APP_ENV=production` | Set a strong 32+ char `SECRET_KEY` in `twiggy-genie/.env` (not the dev placeholder). |
| Container exits immediately with Pydantic `ValidationError` | `SECRET_KEY` is too short or still set to the dev default. Replace it with a random 64-hex-char secret. |
| Browser login succeeds but immediately redirects back to `/login` | Check that you are accessing via `https://` through Cloudflare Tunnel (or `http://127.0.0.1:8080`, not plain `http://<lan-ip>:8080`). |
| `cloudflared-quick` does not start | Wait for `twiggy-genie` to become `(healthy)`; check `docker compose -f docker-compose.selfhost.yml logs twiggy-genie`. |
| MCP client gets `502 Bad Gateway` | Confirm `twiggy-genie` is running and healthy, and that your tunnel service URL points to `http://twiggy-genie:8080` (Docker) or `http://127.0.0.1:8080` (native). |
| Groq chat returns `429` | Upstream Groq API rate/quota limit reached; commerce, REST, and MCP tools continue working normally. |
| Remember to keep PC awake | Since you are self-hosting locally, judges can only reach the URL while Docker Desktop, the container, and the tunnel are running and your machine is awake/online. |
