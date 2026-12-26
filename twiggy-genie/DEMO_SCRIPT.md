# Twiggy Genie — 5–7 Minute Demo Script

1. **Introduction (0:30)**: Open `http://localhost:3000`, introduce Twiggy Genie (*"Your food. Your rules. Your Genie."*), and sign up / log in.
2. **MCP Architecture (1:00)**: Explain how the Next.js BFF proxies to FastAPI, and how Genie calls the 8 tools on `/mcp/` using the user's Bearer token.
3. **Restaurant Discovery (1:00)**: Ask Genie *"Find vegetarian meals in Bengaluru under ₹300"* and show the live SSE tool trace (`search_restaurants`, `get_menu`).
4. **Cart & Allergen Protection (1:30)**: Add a dish to the live cart, then attempt to add an allergen-containing or non-veg dish to demonstrate server-side guardrail rejection.
5. **Order Preview & Confirmation (1:00)**: Click **Preview & Checkout** (or ask Genie to preview) to show the single-use `confirmation_id`, itemized breakdown, and explicit confirmation requirement.
6. **Order Tracking (0:30)**: Confirm the order and view `/orders/[id]` with the live status timeline.
7. **External MCP Client & Evaluation (0:30)**: Show `/api/eval/token` + `/mcp/` Streamable HTTP compatibility and the `32/32` evaluation report.
