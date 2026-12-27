# Phase 11 — Real Frontend + FastAPI Integration Attack Results

**Environment**: Real merged `twiggy-genie/frontend/` production build (`127.0.0.1:3199`) connected via BFF proxy to real FastAPI + disposable SQLite (`127.0.0.1:8058`, `ENFORCE_OPEN_HOURS=true`, frozen `12:00 IST`). **Zero mocked API routes.**

**Result**: **`10 / 10` PASSED** *(0 failures)*

| Check | Result | Evidence |
| :--- | :---: | :--- |
| Unauthenticated `/chat` redirects to `/login` | PASS | `url=http://127.0.0.1:3199/login` |
| Invalid login displays error banner (no false success) | PASS | `"Invalid email or password"` visible, stayed on `/login` |
| Real signup creates user & redirects to `/chat` with saved rule chips | PASS | `"no peanut"` rule chip rendered |
| `tg_token` cookie has `HttpOnly=True` | PASS | Verified via Playwright `ctx.cookies()` |
| Session persists after page reload | PASS | Remained on `/chat` |
| Ordinary user blocked from `/admin/observability` | PASS | `"Administrator access required"` 403 banner shown |
| Profile update persists through BFF `PATCH /api/proxy/auth/me` | PASS | `"Profile saved."` confirmation |
| Empty orders state renders cleanly | PASS | `"No orders yet"` visible |
| Logout clears cookie and redirects to `/login` | PASS | `url=http://127.0.0.1:3199/login` |
| Zero uncaught JS/page errors | PASS | `errors=[]` |

**UNVERIFIED (Real Groq + SSE drop)**: Live browser-driven Groq chat turn + mid-stream SSE kill test (not run to avoid extra Groq quota burn).
