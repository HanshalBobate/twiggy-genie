# Phase 13 MCP Implementation Audit (`PHASE13_AUDIT.md`)

## Verified Server Properties
- **Endpoint**: `/mcp` (and `/mcp/`) served via `_MCPExactPathMiddleware` in `backend/app/main.py` — **no HTTP 307 redirect** on `POST /mcp`.
- **Transport**: Official Python MCP SDK `mcp==2.4.1` `MCPServer.streamable_http_app(json_response=True)`.
- **Authentication**: `MCPAuthMiddleware` validates `Authorization: Bearer <token>` against SHA-256 hashed tokens in `auth_tokens`, checks expiration and `is_active`, and binds `user_id` into `ContextVar`.
- **Exact 8 Tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Identity Safety**: Zero tools accept a `user_id` parameter; external callers cannot impersonate another user.
- **Monetary Clarity**: All prices/totals are documented and returned in integer `*_paise` (`100 paise = ₹1`).
- **Known Protocol Note**: Tool business-rule errors return JSON `{"error": "..."}` inside `content[0].text` with `isError: false`. External clients must inspect both JSON-RPC `error` and `{"error": ...}` in parsed text content.
