# MCP Tool Catalog (`submission/MCP_TOOL_CATALOG.md`)

- **Endpoint**: `POST /mcp` (and `/mcp/`, HTTP `200`, zero redirects)
- **Transport**: Streamable HTTP (`mcp==2.4.1`, `json_response=True`)
- **Authentication**: `Authorization: Bearer <TOKEN>` (from `POST /api/eval/token` or `POST /api/auth/login`)
- **Identity safety**: Zero tools accept a `user_id` parameter.
- **Monetary unit**: Integer paise (`*_paise`, `100 paise = ₹1`).

| # | Tool Name | Inputs | Key Output & Actual Behavior |
| :---: | :--- | :--- | :--- |
| 1 | `search_restaurants` | `query?`, `city?`, `cuisine?`, `vegetarian_only?`, `min_rating?`, `max_price?`, `max_eta_minutes?`, `limit=10` | Returns matching restaurants with `has_vegetarian_options`, `is_vegetarian_only`, `is_open`, `estimated_delivery_minutes`, `eta_is_simulated: true`, and `untrusted_description`. |
| 2 | `get_menu` | `restaurant_id` | Returns restaurant metadata (`has_vegetarian_options`, `is_vegetarian_only`, `untrusted_description`) and dishes with `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price_paise`, `prep_minutes`, `available`. |
| 3 | `add_to_cart` | `dish_id`, `quantity=1` | Adds dish atomically; enforces open restaurant, single-restaurant cart, diet, allergens, and budget. Returns `{"error": ...}` on rule violations. |
| 4 | `view_cart` | *(none)* | Returns authenticated user's `cart_id`, `restaurant_id`, `items[]`, and server-computed `subtotal_paise`. |
| 5 | `preview_order` | *(none)* | Re-validates guardrails, computes fees & simulated ETA (`eta_is_simulated: true`), returns canonical items (`id`, `line_total_paise`), `warnings[]`, and single-use 5-minute `confirmation_id`. |
| 6 | `place_order` | `confirmation_id`, `confirm_high_value=false` | Atomically claims `confirmation_id`, checks snapshot/expiry/ownership, reserves simulated inventory, blocks totals `> 200000` paise unless `confirm_high_value=true`, clears cart, returns `order_id` & `status="PLACED"`. |
| 7 | `track_order` | `order_id` | Returns owned order status, simulated ETA (`eta_is_simulated: true`), restaurant, and `status_history[]`. Rejects cross-user access. |
| 8 | `cancel_order` | `order_id`, `reason?` | Cancels eligible owned orders (`PLACED`, `ACCEPTED`, `PREPARING`), releases simulated inventory reservation, rejects non-cancellable states. |

> **Error contract note**: Tool business-rule errors return JSON `{"error": "..."}` inside `content[0].text` with `isError: false`; clients should check both JSON-RPC `error` and `"error"` in the parsed JSON body.
