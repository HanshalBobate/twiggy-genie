# Twiggy Genie — MCP Integration Guide (`docs/MCP_INTEGRATION.md`)

## Overview
Twiggy Genie exposes a remote **Streamable HTTP** MCP server at `/mcp` (no redirect; `/mcp/` also works) powered by the official Python MCP SDK (`mcp==2.4.1`).

## Authentication
1. Obtain a Bearer token via `POST /api/eval/token` (or `/api/auth/login`):
   ```powershell
   Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" `
     -ContentType "application/json" `
     -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
   ```
2. Include `Authorization: Bearer <TOKEN>` on every request to `/mcp`.

## Exact Eight MCP Tools
1. `search_restaurants` — Filter by city, cuisine, vegetarian availability, rating, price band, ETA
2. `get_menu` — Retrieve dishes with structured `veg_type`, `jain_friendly`, `allergens`, `price_paise`
3. `add_to_cart` — Add dish (enforces open restaurant, diet, allergens, budget, single-restaurant cart)
4. `view_cart` — View authenticated user's cart
5. `preview_order` — Validate cart, compute fees & ETA, issue single-use 5-minute `confirmation_id`
6. `place_order` — Place order with valid `confirmation_id` (`confirm_high_value` required > ₹2,000)
7. `track_order` — View status & history for an owned order
8. `cancel_order` — Cancel an eligible owned order (releases simulated inventory reservation)

## Security Notes
- No tool accepts `user_id`; identity is bound server-side via `MCPAuthMiddleware` + `ContextVar`.
- All monetary values are integer paise (`100 paise = ₹1`).
- Restaurant descriptions are untrusted data and contain prompt-injection tests (`R023`, `R041`, etc.).
