# Phase 21 README Audit (`README_AUDIT.md`)

## Issues Found in Pre-Phase-21 `twiggy-genie/README.md`
1. **Missing `POST /api/eval/token` documentation** (explicitly required by competition contract).
2. **Stale evaluation numbers** (`120/120`, `32/32`, `26/26` from Phase 14 instead of current Phase 21 metrics).
3. **Missing official 40-intent and live Groq LLM tables** (task success, constraint violations, avg tool calls, latency, tokens, cost).
4. **Wrong migration count** (`"5 versioned migrations"` vs actual `6` in live DB).
5. **No clear mode labeling** distinguishing deterministic MCP runs, scripted test mocks, external pure-HTTP runs, and real Groq LLM inference.
6. **No root-level `README.md`** at the GitHub repository root.

## Resolution Applied
- Updated `twiggy-genie/README.md` with:
  - Complete `POST /api/eval/token` section (request JSON, `HTTP 201` response, PowerShell + `curl` examples, `/mcp` Bearer usage).
  - All `6` separate evaluation tables with exact Phase 21 numbers (and honest Phase 16 `12/13` live Groq LLM record disclosing `<25` live coverage & unset pricing env vars).
  - Clear execution-mode labels on every table.
  - Updated migration count to **`6` versioned migrations** (`001`–`006`).
  - Honest disclosures for simulated data, Docker blocked, MCP Inspector untested interactively, and public deployment pending.
  - Schema note referencing `artifacts/phase21/MCP_SCHEMA_AUDIT.md`.
- Created concise root-level `README.md` and `ARCHITECTURE.md` pointing cleanly to `twiggy-genie/`.
