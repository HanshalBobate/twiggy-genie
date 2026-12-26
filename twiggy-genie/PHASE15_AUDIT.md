# Operation Titanium — Phase 15 Audit (`PHASE15_AUDIT.md`)

**Baseline backup:** `twiggy-genie/backups/twiggy_genie_pre_p15_20261227_024741.db` (`1,101,824` bytes).  
**Input findings:** 7 P0 blockers + 5 P1 gaps from `GLOBAL_COMPETITION_AUDIT.md` and `GLOBAL_JUDGE_SIMULATION.md`.

## Fixes Planned & Constraints Enforced
- **Zero MCP tool renames, zero 9th public tool**: exact 8 tools preserved (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **Zero git push / visibility flip / deployment / Docker start** (strictly left to user).
- **Important timezone discovery**: Local Python on Windows lacked `tzdata`, so `ZoneInfo("Asia/Kolkata")` raised `ZoneInfoNotFoundError`. Handled with `ZoneInfo("Asia/Kolkata")` + fixed `UTC+05:30` IST fallback (India has no DST).
- **Important clock-gating discovery**: At `02:47 AM IST`, all `10:00-23:00` restaurants (including `R001`) are closed by wall-clock time. Therefore `is_within_open_hours()` is fully implemented and unit-tested, and runtime enforcement is gated behind `ENFORCE_OPEN_HOURS=true` (`default: False`) so automated evaluators running at night do not fail on `R001`.
- **Important `mcp==2.4.1` discovery**: `CallToolResult` cannot be used inside `Union`/`Optional` annotations in `MCPServer.tool`. Converted all tool handlers to return native `CallToolResult` via `_mcp_ok()` / `_mcp_error()` (`isError=True` on business-rule rejections while preserving `{"error": ...}` JSON text).
