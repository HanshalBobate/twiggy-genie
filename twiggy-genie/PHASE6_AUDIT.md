# Phase 6 Pre-Edit Audit (`PHASE6_AUDIT.md`)

## 1. Existing Implementation Status
- **Backend (Phases 1–4)**: FastAPI + SQLAlchemy 2.0 + SQLite (`twiggy_genie.db` with 120 restaurants, 3,000 dishes, 40 sample intents).
- **MCP Server (Phase 3)**: `mcp==2.4.1` `MCPServer` mounted at `/mcp` with `MCPAuthMiddleware` enforcing `Authorization: Bearer <token>` and `ContextVar` user isolation. Exposes all 8 required tools.
- **Genie Agent (Phase 4)**: `GenieOrchestrator` + `MCPToolExecutor` + `safety.py` + `prompts.py`, default model updated to `openai/gpt-oss-120b`.
- **Frontend (Phase 5)**: Next.js 16 App Router + TypeScript + Tailwind CSS + BFF `HttpOnly` cookie auth (`/api/auth/*`, `/api/proxy/[...path]`).

## 2. Identified Gaps & Hardening Targets
1. **Evaluation Framework**: `backend/evaluation/` does not exist yet. Needs `run_evaluation.py`, `intents.json`, `metrics.py`, `report.py`, `README.md`, and generated `evaluation_report.json`, `evaluation_report.md`, `evaluation_results.csv`.
2. **Live Groq Verification**: `GROQ_API_KEY` is not set in the current environment; live Groq API calls are blocked until a key is provided in `.env`.
3. **Responsive Browser Verification**: Playwright viewport testing across `320, 375, 425, 768, 1024, 1366, 1920` has not yet been executed.
4. **MCP Path Verification**: Verify `/mcp` works directly without relying on a redirect.
