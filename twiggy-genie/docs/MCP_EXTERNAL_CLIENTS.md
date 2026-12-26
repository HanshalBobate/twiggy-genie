# Connecting External MCP Clients (`docs/MCP_EXTERNAL_CLIENTS.md`)

## Client Configuration Example (Sanitized)
```json
{
  "serverUrl": "http://127.0.0.1:8000/mcp",
  "transport": "streamable-http",
  "headers": {
    "Authorization": "Bearer YOUR_EVAL_OR_BEARER_TOKEN"
  }
}
```

## Standalone Python Example
See [examples/external_mcp_client/](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/examples/external_mcp_client/):
- `client.py` — Pure HTTP MCP client (zero Twiggy Genie imports)
- `demo.py --dry-run` — Non-destructive headless ordering demo
- `agent.py` — Independent Groq-powered assistant using only `/mcp`
- `eval_external_mcp.py` — 26-scenario separate-process evaluation suite

## Compatibility Notes
- Both `/mcp` and `/mcp/` respond directly with HTTP `200` (no `307` redirect).
- MCP Inspector (`npx @modelcontextprotocol/inspector`) was not executed interactively in this environment; compatibility was verified by running our standalone `examples/external_mcp_client/eval_external_mcp.py` process over real HTTP against `uvicorn`.
