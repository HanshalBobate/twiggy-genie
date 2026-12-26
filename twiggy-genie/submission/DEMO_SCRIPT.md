# Judge-Day Demo Script (`submission/DEMO_SCRIPT.md`)

See the full runnable copy at [DEMO_SCRIPT.md](../DEMO_SCRIPT.md).

## Quick Summary (3–5 Minutes)
1. **Opening (20s)**: Ordering shouldn't be trapped inside one app — Twiggy Genie exposes 8 MCP tools over `/mcp`.
2. **External MCP Journey (2–3m)**: Run `examples/external_mcp_client/demo.py --base-url http://127.0.0.1:8000` against a disposable copy of `twiggy_genie.db` (discovers 8 tools → searches `R001` → fetches menu → adds `D0001` → previews `₹383.00` → requires explicit `CONFIRM` → places & tracks order).
3. **Safety Proof (30s)**: Run `eval_external_mcp.py` (`26/26 passed` — allergen blocking, `R041` prompt injection, cross-user isolation, `> ₹2,000` high-value block).
4. **Observability (30s)**: Show `/admin/observability` (live SSE badge, populated 8-tool analytics table, `Auth failures`, zero leaked tokens).
5. **Closing (20s)**: Any compatible MCP assistant can plug directly into `/mcp`.

## Offline Fallback
Both `demo.py` and `eval_external_mcp.py` work 100% offline with zero LLM or internet dependency.
