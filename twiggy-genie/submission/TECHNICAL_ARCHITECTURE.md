# Technical Architecture

See diagram: [docs/architecture/system_architecture.svg](../docs/architecture/system_architecture.svg) (Mermaid source: [system_architecture.mmd](../docs/architecture/system_architecture.mmd)).

## Why MCP Is Central (Not Just Another REST API)
REST APIs require custom integration code for every AI assistant. By exposing the **exact same commerce engine** through the official Python MCP SDK (`mcp==2.4.1`, Streamable HTTP `/mcp`), any MCP-capable client discovers all 8 tools dynamically with structured schemas, monetary units (`*_paise`), untrusted-data notices, and Bearer-bound user identity.

## Layered Design
- **A. AI Interfaces**: External MCP clients, standalone Groq agent (`examples/external_mcp_client/agent.py`), and Next.js 16 web chat (`HttpOnly` cookie BFF + SSE).
- **B. Integration Layer**: `/mcp` (no `307` redirect) + FastAPI `/api/*`. Orchestrator forwards `X-Trace-Id` to avoid duplicate observability traces.
- **C. Intelligence & Safety**: Structured intent extraction, deterministic-first recommendations, server-side diet/allergen/budget guardrails, and single-use confirmation IDs.
- **D. Commerce & Simulation**: Single-restaurant atomic carts, strict order lifecycle (`PLACED → ACCEPTED → PREPARING → READY_FOR_PICKUP → OUT_FOR_DELIVERY → DELIVERED`, plus `CANCELLED`/`REJECTED`), `Idempotency-Key` support, simulated inventory (`reserve`/`release`/`commit`), and simulated logistics/ETA.
- **E. Persistence & Observability**: SQLite (`WAL`, `foreign_keys=ON`, 5 versioned migrations, 22 tables), fail-safe secret-redacted `ai_traces`/`ai_trace_events`, and RBAC-protected `/admin/observability` & `/admin/operations`.
