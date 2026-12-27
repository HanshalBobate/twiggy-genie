# Twiggy Genie — Architecture Overview

The authoritative, full architecture document lives at [`twiggy-genie/ARCHITECTURE.md`](twiggy-genie/ARCHITECTURE.md).

## Layer Summary

1. **AI Interfaces**: External MCP assistants (`examples/external_mcp_client/`), Groq-powered Genie agent (`twiggy-genie/backend/app/agent/`), and the Next.js 16 web chat (`twiggy-genie/frontend/`).
2. **Integration Layer**: Remote Streamable HTTP MCP server at `POST /mcp` (`mcp==2.4.1`, zero redirect), per-user Bearer auth middleware (`app/mcp/auth.py`), and `POST /api/eval/token` fresh-user generator.
3. **Commerce & Guardrail Layer**: FastAPI routers (`app/api/`), shared availability/ETA logic (`app/services/delivery.py` — single source of truth for REST and MCP), cart & atomic order services (`app/services/cart_service.py`, `order_service.py`), hard server-side validators (`app/guardrails/validators.py`), simulated inventory (`app/inventory/`), and order lifecycle simulator (`app/logistics/`, `app/services/order_simulator.py`).
4. **Data & Observability Layer**: SQLite (`WAL`, `foreign_keys=ON`, **6 versioned migrations** `001`–`006`), seeded with 120 restaurants and 3,000 dishes, plus admin-only AI & external MCP execution tracing (`app/observability/`).

See also:
- [`twiggy-genie/ARCHITECTURE.md`](twiggy-genie/ARCHITECTURE.md)
- [`twiggy-genie/COMMERCE_ARCHITECTURE.md`](twiggy-genie/COMMERCE_ARCHITECTURE.md)
- [`twiggy-genie/OBSERVABILITY_ARCHITECTURE.md`](twiggy-genie/OBSERVABILITY_ARCHITECTURE.md)
- [`twiggy-genie/docs/architecture/system_architecture.svg`](twiggy-genie/docs/architecture/system_architecture.svg)
