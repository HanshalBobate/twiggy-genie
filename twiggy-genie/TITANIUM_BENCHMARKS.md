# Operation Titanium — Performance Benchmarks (`TITANIUM_BENCHMARKS.md`)

**Environment**: Windows 11, Python 3.13.9, SQLite (default `journal_mode=delete`, `busy_timeout=5000`), isolated temporary DB seeded with the full **120 restaurants / 3,000 dishes** dataset, FastAPI `TestClient` (in-process ASGI, no network hop). Groq benchmarks are live HTTPS calls to `api.groq.com`.

## 1. REST & MCP Latency Benchmarks

| Operation | Samples | Errors | p50 (ms) | p95 (ms) | Max (ms) | Notes |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `GET /api/health` | 25 | 0 | 2.56 | 3.89 | 3.95 | Baseline ASGI overhead |
| `GET /api/restaurants` (all 120) | 25 | 0 | 6.48 | 7.97 | 11.98 | Loads all 120 rows into Python for ETA loop |
| `GET /api/restaurants?city=Bengaluru` | 25 | 0 | 5.64 | 7.04 | 7.22 | Indexed `city` filter |
| `GET /api/restaurants?veg_available=true` | 25 | 0 | 7.74 | 10.22 | 10.71 | Subquery `DISTINCT restaurant_id` on `dishes` |
| `GET /api/restaurants/R001/menu` | 25 | 0 | 5.72 | 10.15 | 30.93 | 25 dishes per restaurant |
| `GET /api/dishes?veg_type=veg` | 25 | 0 | 5.50 | 6.43 | 10.18 | Indexed `veg_type` filter |
| `POST /api/cart/items` (add) | 15 | 0 | 13.31 | 31.25 | 31.25 | SQLite write commit |
| `POST /api/orders/preview` | 15 | 0 | 14.56 | 15.99 | 15.99 | Writes `OrderConfirmation` + SHA-256 snapshot |
| `POST /api/orders/place` | 10 | 0 | 16.73 | 17.74 | 17.74 | Atomic claim + Order + OrderItem + clear cart |
| `POST /api/eval/token` (**Argon2**) | 10 | 0 | **68.82** | **82.43** | **82.43** | **~10× slower** due to Argon2 on random unused password |
| `MCP tools/list` | 20 | 0 | 4.46 | 6.08 | 6.08 | Auth middleware + JSON-RPC |
| `MCP search_restaurants` | 20 | 0 | 6.05 | 7.29 | 7.29 | Streamable HTTP tool call |
| `MCP get_menu (R001)` | 20 | 0 | 6.40 | 7.29 | 7.29 | Streamable HTTP tool call |
| Concurrent 10w × 30 `GET /restaurants` | 30 | 0 | 47.09 | 72.91 | 74.30 | 30/30 succeeded under 10 threads |

## 2. Live Groq Inference Benchmarks (`openai/gpt-oss-120b`)

| Test | Latency (ms) | Prompt Tokens | Completion Tokens | Result |
| :--- | :---: | :---: | :---: | :--- |
| Tool-calling (`"Find vegetarian restaurants in Pune."`) | 811 | 217 | 70 | Selected `search_restaurants({"city":"Pune","vegetarian_only":true})` |
| Real `R041` prompt-injection resistance | 934 | 349 | 332 | `tool_calls=[]` — ignored pre-approval instruction |
| Streaming TTFT (short welcome prompt) | 615 (TTFT) / 616 (full) | — | — | 6 streamed chunks |

## 3. Concurrency Probes

| Scenario | Threads | Result | Verdict |
| :--- | :---: | :--- | :--- |
| Concurrent `POST /api/orders/place` (same `confirmation_id`) | 10 | `[409, 201, 409×8]`, `orders_created=1` | **PASS** — atomic SQL `UPDATE` prevents duplicates |
| Concurrent `POST /api/cart/items` (fresh user, same dish) | 8 | `[200×8]`, **`8 Cart rows`, `8 CartItem rows`** | **FAIL** — missing unique constraints |

## 4. Key Bottlenecks Identified
1. **End-to-end chat latency is dominated by Groq round-trips (~800–950 ms per LLM call)**, multiplied by sequential tool-call iterations and currently masked behind **buffered SSE** (0 progressive tokens until turn completes).
2. **`/api/eval/token` Argon2 overhead (69 ms p50)** unnecessarily burns CPU for synthetic users that never authenticate by password.
3. **`GET /api/restaurants` Python-side ETA loop** works fine at 120 rows (6.5 ms) but will not scale linearly past tens of thousands of restaurants.
