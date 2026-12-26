# Twiggy Genie — Judge-Day Demo Script (`DEMO_SCRIPT.md`)

**Target duration:** 3–5 minutes · **DB policy:** Disposable copy only (never touch live `twiggy_genie.db`).

---

## 0. Prerequisites & Startup (Before Judges Arrive)
- Python venv ready (`twiggy-genie\backend\.venv`), frontend built (`twiggy-genie\frontend\.next`).
- Copy the live DB to a disposable temp path:
  ```powershell
  $proj = "c:\Users\bobat\OneDrive\Desktop\Hackathon\India AI Open\twiggy-genie"
  $demoDb = Join-Path $env:TEMP "twiggy_demo.db"
  Copy-Item "$proj\twiggy_genie.db" $demoDb -Force
  ```
- **Terminal 1 (Backend `:8000`)**:
  ```powershell
  $env:DATABASE_URL = "sqlite:///" + ($demoDb -replace '\\','/')
  cd "$proj\backend"
  .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
  ```
- **Terminal 2 (Frontend prod `:3000`)**:
  ```powershell
  cd "$proj\frontend"
  $env:BACKEND_URL = "http://127.0.0.1:8000"
  .\node_modules\.bin\next.cmd start -H 127.0.0.1 -p 3000
  ```
- **Optional Admin Prep** (for observability step): Sign up your demo admin email in the browser, then promote inside the **temp** DB:
  ```powershell
  cd "$proj\backend"
  .venv\Scripts\python.exe scripts\promote_admin.py --email <your-demo-admin-email>
  ```

---

## 1. Live Narrative (3–5 Minutes)

### Opening — 20 seconds
"Food ordering platforms lock ordering inside their own apps. **Twiggy Genie** exposes a complete, safe food-commerce backend over **MCP** — so *any* AI assistant can discover food, enforce dietary rules, confirm orders, and track delivery without touching a website."

### Demonstration — 2–3 minutes (External MCP Client)
**Terminal 3** (zero Twiggy Genie imports — pure Streamable HTTP `/mcp`):
```powershell
cd "$proj\examples\external_mcp_client"
..\..\backend\.venv\Scripts\python.exe demo.py --base-url http://127.0.0.1:8000
```
Walk judges through the printed output:
1. Connects to `/mcp` with a Bearer token from `POST /api/eval/token`.
2. Discovers all **8 tools** (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) — zero `user_id` args.
3. Selects open restaurant `R001 — Chaat Hub 1` and safe dish `D0001 — Mysore Masala Dosa (₹343.00)`.
4. Calls `add_to_cart` → `view_cart` → `preview_order` (`₹383.00`, simulated ETA `~25 mins`).
5. Prompts for explicit `CONFIRM`, calls `place_order`, and calls `track_order`.

*(Use `--dry-run` if you want to stop safely after `preview_order`.)*

### Safety Demonstration — 30 seconds
Run the 26-scenario external MCP suite:
```powershell
..\..\backend\.venv\Scripts\python.exe eval_external_mcp.py
```
Highlight **26/26 passed**: peanut allergen blocked server-side, prompt injection in `R041` ignored, cross-user access rejected, and orders `> ₹2,000` blocked without explicit high-value confirmation.

### Observability — 30 seconds
Open `http://127.0.0.1:3000/admin/observability` (logged in as your demo admin). Point out:
- Live green SSE indicator.
- All **8 MCP tools** populated with real call counts, success rates, and latencies from the external client you just ran.
- `Auth failures` counter with zero raw bearer tokens stored.

### Closing — 20 seconds
"One backend. Eight MCP tools. Server-enforced safety. Any compatible AI assistant can plug straight into `/mcp` — with simulated inventory and delivery tracking clearly disclosed for the demo."

---

## 2. Offline Fallback & Recovery
- If Groq API or internet drops, **Terminals 1–3 (`demo.py` and `eval_external_mcp.py`) work 100% offline** with zero LLM dependency.
- If a port is busy or demo state gets messy, stop Terminals 1–2 (`Ctrl+C`), re-copy `twiggy_genie.db` to `$env:TEMP\twiggy_demo.db`, and restart. Live `twiggy_genie.db` is never touched.
