# Phase 1 — Authentication & Authorization Attack Results

**Result**: **`20 / 20` PASSED** *(0 failures)*

| Attack | Expected | Actual | Status |
| :--- | :--- | :--- | :---: |
| Missing Bearer token on `/mcp` | `401` | `401` | PASS |
| Invalid Bearer token on `/mcp` | `401` | `401` | PASS |
| Malformed header: empty `Bearer ` | `400/401` | Client rejected (`LocalProtocolError`) | PASS |
| Malformed header: `Basic` scheme | `400/401` | `401` | PASS |
| Malformed header: no scheme | `400/401` | `401` | PASS |
| Tampered JWT-like token | `400/401` | `401` | PASS |
| Tab/control char in header | `400/401` | `401` | PASS |
| Expired Bearer token (REST `/api/auth/me`) | `401` | `401` | PASS |
| Expired Bearer token (MCP `/mcp`) | `401` | `401` | PASS |
| Fresh eval-token users distinct | `A != B` | `A=2, B=3` | PASS |
| Cross-user cart `PATCH` | `403/404` | `404` | PASS |
| Cross-user cart `DELETE` | `403/404` | `404` | PASS |
| Cross-user order `GET` | `404` | `404` | PASS |
| Cross-user order track | `404` | `404` | PASS |
| Cross-user order cancel | `404` | `404` | PASS |
| Ordinary user → `/api/admin/observability/overview` | `403` | `403` | PASS |
| Ordinary user → `/api/admin/operations/overview` | `403` | `403` | PASS |
| Unauthenticated → `/api/admin/observability/overview` | `401` | `401` | PASS |
| Error body secret/traceback leak check | No leaks | `{"detail":"Invalid or expired token"}` | PASS |
| 10 concurrent `POST /api/eval/token` requests | `10` unique | `10` unique | PASS |

**UNVERIFIED**: Cookie auth replay against `/mcp` directly (by design `/mcp` uses Bearer only; BFF proxy translates HttpOnly cookie only on `/api/proxy/*`, not `/mcp`).
