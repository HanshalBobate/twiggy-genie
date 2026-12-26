# Twiggy Genie — Video Recording Storyboard (`VIDEO_STORYBOARD.md`)

**Target duration:** 2–3 minutes · **Status:** Storyboard prepared (video **not yet recorded**).

| Time | Scene | Screen Recording | Narration (Key Point) |
| :---: | :--- | :--- | :--- |
| `0:00–0:20` | **Opening Hook** | Twiggy Genie landing page (`http://localhost:3000`) | "Food ordering shouldn't be trapped inside an app. Meet Twiggy Genie — an MCP-native commerce backend any AI assistant can order from." |
| `0:20–0:40` | **Problem & Architecture** | Architecture SVG (`docs/architecture/system_architecture.svg`) | "Traditional ordering requires a proprietary UI. Twiggy Genie puts 8 standard MCP tools, strict server-side guardrails, and observability behind one Streamable HTTP `/mcp` endpoint." |
| `0:40–1:05` | **MCP Tool Discovery** | Terminal running `demo.py --base-url http://127.0.0.1:8000` | "Here's a standalone Python client with zero Twiggy Genie imports. It connects over `/mcp` with a Bearer token and discovers all 8 tools — none accept a `user_id` parameter." |
| `1:05–1:45` | **Full Ordering Journey** | Same terminal: `search_restaurants` → `get_menu` → `add_to_cart` → `preview_order` → `CONFIRM` → `place_order` → `track_order` | "It finds an open restaurant, picks a safe veg dish, previews the exact price and simulated ETA, waits for explicit human confirmation, places the order, and tracks its simulated lifecycle." |
| `1:45–2:10` | **Safety & Guardrails** | Terminal showing `eval_external_mcp.py` (`26/26 passed`) | "Safety is enforced on the server, not just in prompts — allergens, prompt injections (`R041`), cross-user IDORs, confirmation replay, and orders over ₹2,000 are all blocked automatically." |
| `2:10–2:35` | **Observability & Web App** | `/admin/observability` (live SSE badge + 8-tool analytics table + `external-mcp` traces) and `/orders/[id]` | "Every external MCP call appears live in our AI Operations Console with zero leaked tokens — and the same order shows up in the responsive web app." |
| `2:35–2:50` | **Closing** | Landing page / title card + repo link | "One commerce backend. Eight MCP tools. Multiple AI assistants. Built with honest disclosures for simulated inventory and delivery tracking." |
