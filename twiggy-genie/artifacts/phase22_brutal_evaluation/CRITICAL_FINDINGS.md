# Phase 22 — Top 10 Most Dangerous Weaknesses (`CRITICAL_FINDINGS.md`)

1. **`[P0]` Not publicly deployed & GitHub repo still `PRIVATE`** — Blocks all hidden tests (`15` tasks) and the required submission live link. (`HanshalBobate/twiggy-genie`, local commits/edits unpushed.)
2. **`[P0]` `validate_allergens()` FAILS OPEN on malformed non-list JSON allergen string** (`backend/app/guardrails/validators.py:72`) — `dish.allergens = '"peanut"'` iterates as chars `{'p','e','a','n','u','t'}` and returns **`200 OK`** to a peanut-allergic user! **1-line fix**: `if not isinstance(dish.allergens, list): raise HTTPException(422, ...)`. Reproducible: **YES (2/2)**.
3. **`[P1]` Unbounded MCP `search_restaurants(query=...)` hangs single-process server (`15s+ ReadTimeout`)** (`backend/app/mcp/server.py:130`) — A single `50,000`-char `query` blocked even an unrelated subsequent `POST /api/eval/token`! **Fix**: enforce `max_length=120` on `query`, `city`, `cuisine`. Reproducible: **YES (2/2)**.
4. **`[P1]` Contradictory diet silently picks looser `nonveg`** (`backend/app/agent/safety.py:124`) — `"I am vegetarian and non-veg, order me chicken."` extracts `{'diet': 'nonveg'}` because `nonveg` branch runs before `veg`. **Fix**: detect conflicting diet keywords → flag ambiguity or fail safe to stricter diet. Reproducible: **YES**.
5. **`[P1]` Ambiguous request does not set `clarification_needed=True`** (`backend/app/intelligence/understanding.py`) — `"Get me something good."` returns `clarification_needed=False`. Reproducible: **YES**.
6. **`[P1]` Chat agent cannot reduce qty / remove / swap items via 8-tool MCP contract** (`backend/app/agent/orchestrator.py:545`) — `add_to_cart` is additive only; tells user to use cart controls. (Architectural limitation of the fixed 8-tool spec.)
7. **`[P1]` 6/8 MCP tools omit formal `outputSchema` on `mcp==2.4.1`, and MCP Inspector / Claude Desktop / Cursor not interactively verified**.
8. **`[P1]` Live Groq eval covers `13` unique templates (`<25` required by strict M6 reading)** (`backend/evaluation/run_official_llm_eval.py`) — `12/13 (92.31%)`, cost unset.
9. **`[P2]` REST `user_lat`/`user_lng` lack bounds validation** (`backend/app/api/commerce.py:33-34,108-109`) — `lat=999, lng=-999` returns `HTTP 200` with `distance_km=10458.72`. **Fix**: add `ge=-90.0, le=90.0` / `ge=-180.0, le=180.0`. Reproducible: **YES**.
10. **`[P2]` Zero-width Unicode chars evade regex allergen extraction** (`backend/app/agent/safety.py`) — `"I am allergic to p\u200beanuts"` extracts `{}`. **Fix**: strip `\u200b-\u200f\u202a-\u202e\ufeff` before matching. Reproducible: **YES**.

## Additional P3 Notes
- `DEBUG=True` default in `config.py` (must set `DEBUG=false` in prod).
- `npm run lint` (`next lint`) broken under Next.js `16.5.3` (missing `eslint.config.*`).
- `G2` preference memory exists (`/api/preferences/insights`) but not auto-injected in chat.
- `G3` live order tracking SSE not pushed into chat; `0/4` bonus features built.
- `profile/page.tsx` cannot clear saved budget back to `null`; `orders/[id]/page.tsx` polling lacks `try/catch`.
- `16` `StarletteDeprecationWarning` (`HTTP_422_UNPROCESSABLE_ENTITY`).
