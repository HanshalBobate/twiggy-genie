# Phase 12 — Bounded Performance & Resilience Results

**Target**: `GET /api/restaurants?city=Bengaluru&limit=20` against disposable SQLite (`prod_clock_server.py`, single uvicorn worker, `ENFORCE_OPEN_HOURS=true`).

| Concurrent Users | Requests | Errors | p50 Latency | p95 Latency | Max Latency |
| ---: | ---: | ---: | ---: | ---: | ---: |
| `1` | `1` | **`0`** | `305.5 ms` | `305.5 ms` | `305.5 ms` |
| `5` | `5` | **`0`** | `474.5 ms` | `476.0 ms` | `476.0 ms` |
| `10` | `10` | **`0`** | `532.3 ms` | `542.5 ms` | `542.5 ms` |
| `25` | `25` | **`0`** | `1,072.7 ms` | `1,123.1 ms` | `1,124.8 ms` |

## Observations & Bottlenecks
1. **Zero errors / zero SQLite lock failures** up to `25` concurrent read requests.
2. **Primary latency driver**: `GET /api/restaurants` scans matching rows + runs dish-prep aggregation + computes Python ETA per row (single uvicorn worker serializes CPU). Still comfortably `<1.2s` at `25` concurrent users for a 120-restaurant dataset.
3. **Critical DoS bottleneck found in Phase 5**: One `50,000`-char `query` in MCP `search_restaurants` **stalls the entire single-process server for >15 seconds** (see `MCP_PROTOCOL_RESULTS.md`).
