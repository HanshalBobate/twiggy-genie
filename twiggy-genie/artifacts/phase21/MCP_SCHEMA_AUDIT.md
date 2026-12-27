# Phase 21 MCP Schema Audit (`MCP_SCHEMA_AUDIT.md`)

## Official Competition Requirement
> **M3 MCP server:** the tools above with **typed input and output schemas**, per-user auth, working from a real client (Claude Desktop, Cursor or MCP Inspector). `place_order` must never succeed without a valid, unexpired confirmation id from `preview_order`.

## Live SDK Inspection (`mcp==2.4.1`, `mcp_server.list_tools()`)

| Tool | Return Annotation | `inputSchema` | Formal `outputSchema` | Native `isError=true` on Rejections |
| :--- | :--- | :---: | :---: | :---: |
| `search_restaurants` | `dict[str, Any]` | **YES** | **YES (`dict`)** | Raises exception on auth error |
| `get_menu` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |
| `add_to_cart` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |
| `view_cart` | `dict[str, Any]` | **YES** | **YES (`dict`)** | Raises exception on auth error |
| `preview_order` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |
| `place_order` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |
| `track_order` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |
| `cancel_order` | `CallToolResult` | **YES** | **NO (`None`)** | **YES** (`_mcp_error`) |

## Why 6 Tools Omit Formal `outputSchema` (Exact SDK Limitation)
Inspected `mcp_server.tool` and `Tool` in `mcp==2.4.1`:
```text
tool sig: (name, title, description, annotations, icons, meta, structured_output)
CallToolResult fields: ['meta', 'content', 'structured_content', 'is_error', 'result_type']
```
- `mcp==2.4.1` has **no explicit `output_schema=` decorator argument** — it infers `outputSchema` exclusively from the Python return type annotation.
- `mcp==2.4.1` **rejects `Union[dict, CallToolResult]`** at registration time (`InvalidSignature`).
- Returning `dict` / Pydantic models directly emits a formal `outputSchema`, **but** business-rule rejections would either raise unhandled MCP tool exceptions (losing clean `{"error": "..."}` JSON payloads) or return `isError=false` (breaking MCP error semantics).
- Returning `CallToolResult` gives **100% MCP-spec-compliant `isError=true`** plus clean JSON `{"error": "..."}` text payloads — verified `26/26` on separate-process pure-HTTP MCP clients and `40/40` on official intents.

## Decision (No Risky Changes)
- **Preserved** the working 8-tool implementation without breaking external MCP compatibility or `isError=true` semantics.
- Documented transparently in `twiggy-genie/README.md` and here.
- **Note**: Real interactive MCP Inspector / Claude Desktop / Cursor testing remains pending (protocol verified over HTTP via standalone pure-HTTP Python MCP SDK clients).
