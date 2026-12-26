# Phase 11 Intelligence Audit (`PHASE11_AUDIT.md`)

## Existing Capabilities Inspected
- **`backend/app/agent/safety.py`**: Regex-based `extract_constraints()` (diet, allergens, `max_budget`, `max_eta_minutes`, `spice_preference`) with Phase 9 negation & word-boundary fixes; `normalize_allergen()` synonym map; `is_explicit_confirmation()` & `is_high_value_confirmation()`.
- **`backend/app/agent/orchestrator.py`**: Multi-turn loop over Groq `openai/gpt-oss-120b` with progressive SSE streaming, independent `place_order` consent gate, and Phase 10 `TraceCollector` instrumentation.
- **`backend/app/agent/prompts.py`**: System prompt referencing extracted constraints and `pending_confirmation_id`.
- **`backend/app/agent/tool_executor.py`**: Persistent `httpx.AsyncClient` Streamable HTTP MCP client.
- **`backend/app/services/delivery.py`**: Haversine + deterministic fallback ETA calculator.
- **`backend/app/guardrails/validators.py`**: Authoritative server-side diet, allergen, and budget enforcement.

## Identified Gaps to Address in Phase 11
1. No structured separation of `explicit_constraints`, `saved_preferences`, and `session_context`, nor extraction of `cuisine`, `city`, `people_count`, `dish_keywords`, or history references (`"like last time"`).
2. No deterministic weighted restaurant or dish recommendation/ranking engine with explainable trade-offs.
3. No read-only preference memory summarizing a user's real past order history (cuisines, favorite restaurants, typical budget).
4. Orchestrator does not deduplicate identical repeated tool calls inside a single turn or emit structured `intelligence_extracted` observability events.
5. Frontend `/chat` does not display extracted constraint summary chips.
