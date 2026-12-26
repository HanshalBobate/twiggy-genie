# Observability Architecture (`OBSERVABILITY_ARCHITECTURE.md`)

Twiggy Genie records fail-safe, secret-redacted execution traces in SQLite (`ai_traces` and `ai_trace_events`) with an admin-only live SSE console at `/admin/observability`.

## Two Trace Origins (Zero Duplicates)

```mermaid
flowchart LR
    Web["Web Chat (/api/chat)"] --> Orch["GenieOrchestrator (TraceCollector)"]
    Orch -->|"X-Trace-Id header"| MCP["/mcp Streamable HTTP"]
    MCP -->|"source=internal_agent (skip duplicate)"| Tool["8 MCP Tools"]

    Ext["External MCP Client / Agent"] -->|"No X-Trace-Id"| Auth["MCPAuthMiddleware"]
    Auth -->|"401"| AuthFail["AITrace (auth_failed, user_ref=anonymous)"]
    Auth -->|"source=external_mcp"| ToolExt["8 MCP Tools (_record_external_mcp_tool)"]
    ToolExt --> ExtTrace["AITrace (model=external-mcp)"]
```

- **Website / Orchestrator traces**: Created by `GenieOrchestrator` with `model=settings.groq_model` (`openai/gpt-oss-120b`), capturing `request_received`, `intelligence_extracted`, model calls, tool calls, guardrails, and completion. `MCPToolExecutor` forwards `X-Trace-Id` so `/mcp` knows the call is already traced and **skips creating a duplicate `AITrace`**.
- **Direct External MCP traces**: When `/mcp` receives a request without `X-Trace-Id`, `MCPAuthMiddleware` marks `source="external_mcp"` and `_record_external_mcp_tool()` writes a lightweight `AITrace(model="external-mcp", session_id="mcp:<user_ref[:8]>")` plus `tool_execution_completed` or `tool_execution_failed` (feeding directly into `MCP Tool Analytics`).
- **Unauthorized MCP requests**: `MCPAuthMiddleware` emits a sanitized `auth_failed` (`status="blocked"`, `user_ref="anonymous"`) event **without** recording raw bearer tokens or `Authorization` headers.

## Reliability & Privacy Guarantees
- **Fail-safe isolation**: All trace writes occur inside an isolated `SessionLocal()` session wrapped in `try/except`; observability failures never break ordering or MCP calls.
- **Redaction**: `app/observability/sanitizer.py` strips keys matching `password|secret|token|authorization|api_key|cookie|credential|card|cvv|ssn` and masks `Bearer ...` / `gsk_...` strings.
- **Access Control**: All `/api/admin/observability/*` endpoints require `require_admin`.
