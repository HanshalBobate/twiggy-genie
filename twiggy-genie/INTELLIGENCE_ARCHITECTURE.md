# Genie Intelligence Architecture (`INTELLIGENCE_ARCHITECTURE.md`)

```mermaid
flowchart LR
    Msg["User Message"] --> Und["understanding.py (StructuredUnderstanding)"]
    Und --> Orch["GenieOrchestrator (dedup + bounded loop)"]
    Pref["preferences.py (Order history insights)"] --> Rec["recommendations/engine.py"]
    Guard["guardrails/validators.py (hard safety exclusion)"] --> Rec
    Rec --> API["/api/recommendations/* & /api/preferences/insights"]
    Orch --> Obs["Phase 10 TraceCollector (intelligence_extracted)"]
    Orch --> MCP["8 MCP Tools (/mcp)"]
```

## Key Design Decisions
- **Hard Safety Before Soft Ranking**: `recommend_restaurants()` and `recommend_dishes()` exclude closed restaurants, dietary mismatches, and allergen-containing dishes via `guardrails/validators.py` before scoring.
- **Configurable Weights (`RankingWeights`)**: Preference relevance (`0.25`), budget fit (`0.25`), delivery ETA (`0.20`), cuisine match (`0.15`), rating (`0.10`), distance (`0.05`). Missing metadata is never invented.
- **Zero-Transcript Preference Memory**: `build_preference_insights()` derives top cuisines, favorite restaurants, and typical order totals strictly from real past `Order` rows and never overrides explicit `UserProfile` rules.
- **Duplicate Tool-Call Deduplication**: Identical read-only calls (`search_restaurants`, `get_menu`, `view_cart`) within a single turn reuse cached results and log `tool_call_deduplicated`.
