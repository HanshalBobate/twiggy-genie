# Phase 10 — AI Agent Behavior Results

**Deterministic Agent/NLU Result**: **`9 / 10` PASSED, `1` `P1` FAILURE**

## Failure Discovered
- **`[P1]` `ambiguous_request_asks_clarification`**
  - **Input**: `understand_message("Get me something good.")`
  - **Expected**: `clarification_needed = True` (brief M4 requires asking one clarifying question when ambiguous).
  - **Actual**: `clarification_needed = False`.
  - **Affected code**: `backend/app/intelligence/understanding.py`.
  - **Reproducible**: **YES**.

## Verified Passes (`9/9`)
- `"Make it two."` → target quantity `2` (`parse_target_quantity`).
- `"Actually, make it one."` → target quantity `1`.
- `"Add two more."` → `None` (incremental, not target).
- Bare `"Yes."` confirms ONLY when `pending_confirmation_id` exists; blocked when `None`.
- `"I changed my mind."`, `"Swap this dish."`, `"Remove the dessert."` → all blocked from triggering `place_order`.
- Budget change `"Actually keep budget under ₹200."` updates `max_budget` from `500` → `200`.

## Known Structural Gap (From Phase 20 Audit)
- **Quantity reduction / item removal / dish swap via chat**: `orchestrator.py:545` cannot reduce/remove/swap items through the 8-tool MCP contract because `add_to_cart` is additive only (no `remove_from_cart` or `update_cart_item` tool).

## Live Groq SDK Health Probe (1 minimal request)
- **Status**: `GROQ_LIVE_OK` (`openai/gpt-oss-120b` reachable in **`721 ms`**, `73` prompt tokens, `16` completion tokens — note `reply=""` because `max_tokens=16` was consumed by internal reasoning tokens on this reasoning model!).
- **Full live multi-turn benchmark**: Not re-run in Phase 22 to avoid unnecessary quota burn. Historical Phase 16 record: `12/13 (92.31%)`, `0` violations, `47,913` tokens.
