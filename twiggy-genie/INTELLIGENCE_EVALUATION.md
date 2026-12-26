# Intelligence Evaluation Summary (`INTELLIGENCE_EVALUATION.md`)

## Test Suite Breakdown
- **Execution Mode**: `deterministic_backend` / `mocked_llm` (kept strictly separate from live Groq tests)
- **Total Scenarios in `tests/test_intelligence.py`**: **56**
  - **53** parametrized natural-language understanding scenarios (diet, negation, time vs. money separation, cuisine, city, dish keywords, people count, history references, allergen synonyms, clarification detection)
  - **1** deterministic restaurant & dish recommendation test (verifies hard exclusion of closed, non-veg, and peanut-containing restaurants + explainable ranking & spice match)
  - **1** persistent preference memory test (real past `Order` aggregation)
  - **1** orchestrator duplicate read-only tool-call deduplication test

## Baseline vs. Phase 11
- Before Phase 11: no structured `StructuredUnderstanding`, no weighted recommendation engine, no order-history preference insights, no duplicate tool-call deduplication, and no frontend constraint pills.
- After Phase 11: `"Lactose intolerant"` gap caught and fixed immediately; all **56/56** intelligence tests pass.
