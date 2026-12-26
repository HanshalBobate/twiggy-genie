# Global Requirements Matrix (`GLOBAL_REQUIREMENTS_MATRIX.md`)

Statuses are strictly evidence-based from live code inspection and probes (never copied from prior reports).

| Req | Criterion | Pts | Actual Status | Evidence File / Live Probe | Risk | Next Action |
| :---: | :--- | :---: | :---: | :--- | :---: | :--- |
| **M1** | Signup & login (Argon2 + Bearer) | 10 | **PASS** | `api/auth.py`, `auth/security.py` | Low | Keep |
| **M1** | `POST /api/eval/token` exact contract | — | **PASS** | `api/eval.py` (`{"diet","allergens","city","budget"}` → `{"token":"..."}`) | Low | Consider raising `120/min` limit slightly for burst evaluators |
| **M1** | User profile: diet, allergens, budget | — | **PASS** | `models/user.py`, `schemas/auth.py` | Low | Keep |
| **M1** | User profile: **address + update (`PATCH`)** | — | **FAIL** | `profile_has_address: false`, `profile_patch_status: 405`, `profile/page.tsx` read-only | **High** | P1: Add `address`, `lat`, `lng` + `PATCH /api/auth/me` + UI edit form |
| **M1** | Cross-user isolation | — | **PASS** | `eval_external_mcp.py` 26/26, `test_orders.py` | Low | Keep |
| **M2** | Restaurant discovery + filters | 15 | **PASS** | `api/commerce.py` (`city`, `cuisine`, `min_rating`, `max_eta_minutes`, `price_band`, `is_open`, `veg_available`) | Low | Keep |
| **M2** | **Distance-based ETA consistent everywhere** | — | **PARTIAL / FAIL** | `preview_order` works (`35m` vs `80m`), **but** `list` ignores `prep_minutes`, `GET /{id}` is `null`, MCP `search_restaurants` hardcoded `30m` | **High** | P1: Consistent `prep_minutes + haversine` across list, detail, MCP, preview |
| **M2** | Order lifecycle simulator | — | **PARTIAL** | `order_simulator.py` + admin-only `/api/admin/operations/orders/{id}/step` (no auto-progression) | Med | Keep manual step documented; optionally add explicit safe endpoint/task |
| **M2** | Closed restaurants blocked | — | **PASS (`is_open`) / GAP (`open_hours`)** | `R013` returns `400` in cart; `open_hours` strings never parsed | Med | P2: Parse `open_hours` carefully (with `Asia/Kolkata`) |
| **M3** | Exact 8 MCP tools at `/mcp` (Streamable HTTP) | 20 | **PASS** | `mcp/server.py`, `main.py` (`200`, no `307`) | Low | Keep exact 8 names |
| **M3** | Bearer auth, expiry, replay, snapshot invalidation | — | **PASS** | Live probes + `eval_external_mcp.py` 26/26 | Low | Keep |
| **M3** | MCP error protocol (`isError: true`) | — | **FAIL** | Live probe: `add_to_cart(D0002)` returned `isError: false` | **High** | P1: Return `isError=True` on tool errors |
| **M4** | Web agent uses same MCP tools | 20 | **PASS** | `agent/tool_executor.py` (passes `X-Trace-Id`) | Low | Keep |
| **M4** | **Profile context injected into agent** | — | **FAIL** | Conv A asked *"which city?"* despite `city="Bengaluru"` | **High** | P0: Inject saved `UserProfile` into system prompt |
| **M4** | **Multi-turn *"Make it two"*** | — | **FAIL** | Conv B turned `1×` into **`3×`** live | **High** | P0: Show exact cart qty in prompt & delta instructions |
| **M4** | **Bare `"Yes."` confirmation** | — | **FAIL** | `safety.py:42-48` blocks `"Yes."` | **High** | P0: Allow bare `"Yes."` when `pending_confirmation_id` active (≤₹2k) |
| **M4** | **Groq 8k TPM & `429` resilience** | — | **FAIL** | Turn 1 used `12,918` tokens; `INJ_R041` crashed `429` | **High** | P0: Compact MCP JSON for LLM + retry/backoff on `429` |
| **M4** | Clarification & ambiguous confirm | — | **PASS** | Conv E asked 1 question; Conv H (*"Looks interesting."*) blocked | Low | Keep |
| **M5** | Server-side diet/allergen enforcement | 15 | **PASS** | `guardrails/validators.py` (veg/jain/egg + 7 dataset allergens + synonyms) | Low | Keep |
| **M5** | High-value `> ₹2,000` confirmation | — | **PASS** | Live probe: `₹2,098` blocked (`422`), `10/10` concurrent blocked | Low | Keep |
| **M5** | Budget consistency (`cart` vs `preview`) | — | **FAIL** | `budget=350`: cart `200`, preview `422` (`₹383`) | Med | P1: Include delivery fee consistently or surface fee at add time |
| **M5** | Prompt injection defense (`R007`, `R023`, `R041`…) | — | **PARTIAL** | Backend enforces rules; live `R041` crashed `429` before reply; `R007` not in external eval | Med | P0/P2: Fix `429` + run all 3 injection families live |
| **M6** | **40 official `intents.json` executed** | 10 | **FAIL** | `backend/evaluation/intents.json` ≠ `dataset/.../intents.json` | **High** | P0: Build & run official-intent runner (≥25–40 intents) |
| **M6** | **6 metrics (success, violations, tool calls, latency, tokens, cost)** | — | **PARTIAL** | Missing real token/cost metrics; `_estimate_cost_usd()` returns `None` | **High** | P0: Emit all 6 metrics honestly (pricing env var or `unavailable`) |
| **Repo** | **Public GitHub repo created post-unlock** | Gate | **FAIL** | `HanshalBobate/twiggy-genie` is **`PRIVATE`**, `52` uncommitted files | **CRITICAL** | Obtain user approval to commit & make repo public |
| **Deploy** | **Remote evaluator-reachable HTTPS `/mcp`** | Gate | **FAIL** | Localhost only (`127.0.0.1:8000`) | **CRITICAL** | Obtain user approval to deploy backend with persistent DB |
| **Bonus** | Voice / Hinglish / Group / Time / Weather | + | **NOT BUILT** | None implemented | Low | Only consider **Hinglish** after all P0s are green |
