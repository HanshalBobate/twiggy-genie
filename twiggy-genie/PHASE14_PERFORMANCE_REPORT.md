# Phase 14 Performance & Reliability Report (`PHASE14_PERFORMANCE_REPORT.md`)

All benchmarks were executed against a **temporary copy of `twiggy_genie.db`** served by live `uvicorn` (`127.0.0.1:8018`) — live database untouched. Raw data: [artifacts/phase14/perf_results.json](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/artifacts/phase14/perf_results.json).

## 1. Keep-Alive Endpoint Latencies (1 User)
| Endpoint | Samples (`n`) | Avg (ms) | p50 (ms) | p95 (ms) | Error Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `GET /api/health` | 25 | 1.58 | 1.55 | 1.87 | 0.0% |
| `GET /api/restaurants` | 25 | 3.93 | 3.71 | 4.67 | 0.0% |
| `GET /api/restaurants/{id}/menu` | 25 | 4.11 | 4.10 | 4.67 | 0.0% |
| `POST /api/cart/items` | 10 | 12.85 | 8.65 | 49.64 | 0.0% |
| `POST /api/orders/preview` | 10 | 9.60 | 8.82 | 16.30 | 0.0% |
| MCP `search_restaurants` (Streamable HTTP) | 15 | 15.05 | 11.56 | 51.72 | 0.0% |

> **Note on fresh-connection overhead**: Without HTTP keep-alive on Windows loopback, each fresh `httpx.get()` incurred ~300–350 ms TCP connection overhead; reusing a persistent connection drops REST reads to **1.5–4.1 ms** and MCP calls to **11.56 ms p50**.

## 2. Concurrency Sweep (`GET /api/restaurants`, non-keep-alive threads)
| Concurrency | Ok / Total | Avg (ms) | p50 (ms) | p95 (ms) | Error Rate |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 1 user | 1 / 1 | 332.55 | 332.55 | 332.55 | 0.0% |
| 5 users | 5 / 5 | 487.84 | 491.30 | 492.52 | 0.0% |
| 10 users | 10 / 10 | 557.27 | 560.72 | 568.17 | 0.0% |
| 25 users | 25 / 25 | 1058.08 | 1045.51 | 1141.62 | 0.0% |

## 3. Transactional Race & Guardrail Concurrency
| Scenario | Result | DB Integrity |
| :--- | :--- | :--- |
| 10 concurrent `place_order` (same `confirmation_id`, `₹383.00`) | **1 × HTTP `201`**, **9 × HTTP `409`**, `0` other codes (`single_order_enforced: true`) | `POST_PERF_ORDERS: 1`, `POST_PERF_FK_ERRORS: 0` |
| 10 concurrent `place_order` (`₹3,470.00` without `confirm_high_value`) | **10 × HTTP `422`** (`all_422_blocked: true`) | `0` orders created |

## 4. Investigation: Why Deterministic Evaluation Reports `avg_mcp=0.12`
`backend/evaluation/run_evaluation.py` intentionally tests REST endpoints directly for most of its 32 scenarios and executes `/mcp` in 3 MCP-specific scenarios (~4 MCP calls / 32 scenarios ≈ `0.12`). This is **not** a measurement bug or broken integration — full 26-scenario external Streamable HTTP MCP coverage runs separately in `examples/external_mcp_client/eval_external_mcp.py` (`26/26 passed`).

## 5. Previously Measured Live Groq Latency (Phase 13)
- Independent Groq `openai/gpt-oss-120b` agent (`examples/external_mcp_client/agent.py`) over live HTTP `/mcp`: **`3,979 ms`** end-to-end multi-step tool-calling turn.
