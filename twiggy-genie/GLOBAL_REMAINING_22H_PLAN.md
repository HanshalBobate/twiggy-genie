# Remaining 22-Hour Action Plan (`GLOBAL_REMAINING_22H_PLAN.md`)

**STOP:** Do NOT implement until reviewed. Reserve the final **4 hours** strictly for regression, rehearsal, and submission checks!

## Priority Queue

| Pri | Task | Pts Impact | Est. Time | Risk | Verify Time | Confidence |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **P0** | Fix `safety.py` bare `"Yes."` confirmation (when `pending_confirmation_id` active, ≤₹2k) | M4 (20) | 15m | Low | 10m | Very High |
| **P0** | Inject saved `UserProfile` (`city`, `diet`, `allergens`, `budget`) + current cart items/qty into `build_system_prompt()` (fixes *"which city?"* & *"Make it two."* → `3×`) | M4 (20) | 45m | Low | 20m | Very High |
| **P0** | Compact MCP JSON returned to Groq + add `429` exponential backoff retry (stops `8,000 TPM` crashes on `R041` / menu lookups) | M4/M5 (35) | 1h | Low | 20m | Very High |
| **P0** | Build & run `run_official_intents.py` on official `dataset/.../intents.json` (≥25–40 intents, all 6 metrics + CSV/JSON/MD) | M6 (10) | 2h | Low | 45m | Very High |
| **P0** | Deploy backend + persistent SQLite volume behind HTTPS so remote evaluator can reach `/mcp` *(needs user approval)* | Gate | 2h | Med | 30m | Very High |
| **P0** | Commit final code, verify zero secrets, make GitHub repo **PUBLIC** *(needs user approval)* | Gate | 20m | Low | 10m | Very High |
| **P1** | Add `address`, `lat`, `lng` to `UserProfile` + `PATCH /api/auth/me` + editable `profile/page.tsx` | M1 (10) | 1.5h | Low | 20m | High |
| **P1** | Unify distance-based ETA (`prep_minutes` + `haversine`) in `list_restaurants`, `GET /{id}`, MCP `search_restaurants`, and `preview_order` | M2 (15) | 1.5h | Low | 20m | High |
| **P1** | Return MCP `isError=True` on business-rule rejections in `mcp/server.py` | M3 (20) | 45m | Med | 20m | High |
| **P1** | Fix `budget` check consistency between `cart_service.py` and `order_service.py` (include delivery fee) | M5 (15) | 20m | Low | 10m | High |
| **P2** | Add `R007` & `R077` prompt-injection tests + `open_hours` (`Asia/Kolkata`) helper *(careful w/ test clocks)* | M2/M5 | 45m | Med | 15m | Med |
| **P3** | Bonus: **Hinglish** prompt line + 3 live eval cases *(only if ahead of schedule!)* | Bonus | 45m | Low | 15m | Med |

## 22-Hour Schedule
- **Hours 0–3 (`3h`)**: All P0 agent/safety fixes (bare `"Yes."`, profile + cart state in prompt, compact JSON + `429` retry) + live re-run of Conversations A–I.
- **Hours 3–6 (`3h`)**: P1 backend/MCP fixes (`address` + `PATCH /api/auth/me`, unified distance-based ETA, MCP `isError=True`, budget fee consistency).
- **Hours 6–10 (`4h`)**: P0 official M6 `intents.json` evaluator (all 40 intents throttled + 6 metrics + JSON/CSV/MD).
- **Hours 10–13 (`3h`)**: P0 remote HTTPS deployment (Railway/Render/Fly persistent volume) + remote `eval_external_mcp.py` verification + user-approved commit & public repo flip.
- **Hours 13–16 (`3h`)**: P2 polish (`R007` injection test) + optional Hinglish bonus + record 2–3 min video from `VIDEO_STORYBOARD.md`.
- **Hours 16–18 (`2h`)**: **Reserved — Full Regression Testing** (`pytest`, 32-scenario eval, 40-intent eval, 26-scenario remote MCP eval, Playwright QA, `tsc`/`next build`).
- **Hours 18–19 (`1h`)**: **Reserved — Judge-Day Demo Rehearsal** (timed 3–5 min run + offline fallback test).
- **Hours 19–20 (`1h`)**: **Reserved — Final Submission & Repository Verification** (public repo URL, live `/mcp` URL, fresh-clone README check, zero secrets).
- **Hours 20–22 (`2h`)**: **Safety Buffer** (zero risky changes).
