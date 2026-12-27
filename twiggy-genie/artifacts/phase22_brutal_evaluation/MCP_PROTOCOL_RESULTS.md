# Phase 5 — Independent Pure-HTTP MCP Protocol & Tool Attack Results

**Result**: **`12 / 13` PASSED, `1` CRITICAL `P1` DoS/HANG FAILURE**

## CRITICAL `P1` FAILURE DISCOVERED
- **Test**: `mcp_oversized_query_safe`
- **Reproduction**: Initialize a valid Streamable HTTP MCP session at `/mcp`, then invoke `tools/call` → `search_restaurants(query="A" * 50000)`.
- **Expected**: Fast rejection (`<1s`, e.g., `isError=true` / max-length validation) without impacting other callers.
- **Actual**: **`httpx.ReadTimeout` (`15s+` hang)** — and **FROZE the entire single-process FastAPI server**, causing an unrelated subsequent `POST /api/eval/token` request from another client to also time out!
- **Root Cause (`backend/app/mcp/server.py:130`)**: `search_restaurants(query: str | None = None, ...)` performs an unbounded `Restaurant.name.ilike(f"%{query}%") | Restaurant.cuisine.ilike(f"%{query}%")` with **zero `max_length` constraint**.
- **Recommended Fix**: Enforce `max_length=120` (via `Annotated[str, Field(max_length=120)]` or explicit rejection check) on `query`, `city`, and `cuisine` in both MCP `search_restaurants` and REST `GET /api/restaurants`.
- **Reproducible**: **YES (2/2 runs)**.

## Verified Passes (`12/12`)
- Exact 8 tools exposed (`add_to_cart`, `cancel_order`, `get_menu`, `place_order`, `preview_order`, `search_restaurants`, `track_order`, `view_cart`) — zero admin tools leaked.
- Zero `user_id` parameters in any `inputSchema`; spoofing extra `user_id` arg in `view_cart` ignored (never returned User A's items).
- `isError=true` verified on: invalid dish, invalid restaurant, allergen block, `null` allergen block, invalid `order_id`, cross-user `track_order`, malformed `open_hours` (`25:99-99:00`).
- Wrong argument type (`quantity="not-an-int"`) rejected cleanly by SDK validation.
- Malformed raw JSON body → HTTP `400`.

**UNVERIFIED**: Interactive testing in Claude Desktop / Cursor / MCP Inspector UI (protocol verified via standalone pure-HTTP client).
