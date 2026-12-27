# Phase 8 & 9 — REST API Fuzzing, Lifecycle & Logistics Results

**Result**: **`13 / 14` PASSED, `1` `P2` FAILURE**

## Fuzzing (`10/10` safe — zero 500s, zero tracebacks)
| Test | Endpoint | Status | Notes |
| :--- | :--- | :---: | :--- |
| SQLi string in `city` | `GET /api/restaurants?city=' OR 1=1;--` | `200` | Parameterized SQLAlchemy query — returned empty safe result |
| XSS string in `city` | `GET /api/restaurants?city=<script>alert(1)</script>` | `200` | JSON API safe |
| Unicode + null byte | `GET /api/restaurants?city=बेंगलुरु%00` | `200` | No crash |
| `min_rating=999` | `GET /api/restaurants?min_rating=999` | `422` | Validated |
| `limit=-5` / `limit=999999` | `GET /api/restaurants?limit=...` | `422` | Validated |
| `sort_by=password_hash` | `GET /api/restaurants?sort_by=password_hash` | `422` | Whitelist regex enforced |
| Path traversal | `GET /api/restaurants/..%2F..%2Fetc%2Fpasswd` | `404` | Blocked |
| Out-of-range coords | `GET /api/restaurants?user_lat=999&user_lng=-999` | `200` | No crash (see P2 bug below!) |

## Logistics & Lifecycle (`3/4` PASSED, `1` `P2` FAILURE)
- **`[P2]` FAIL `invalid_lat_lng_rejected_422`** (`backend/app/api/commerce.py:33-34, 108-109`):
  - `GET /api/restaurants/R001?user_lat=999&user_lng=-999` returns **`HTTP 200`** with nonsense **`distance_km = 10458.72`** because `Query()` lacks `ge=-90, le=90` / `ge=-180, le=180` (unlike `schemas/auth.py`).
  - **Fix**: Add `ge=-90.0, le=90.0` on `user_lat` and `ge=-180.0, le=180.0` on `user_lng`.
- **PASS** `rest_overnight_r010_closed_at_12_ist` (`is_open=False`, matches MCP!)
- **PASS** `cancel_placed_and_double_cancel_409` (`200` then `409`)
- **PASS** `track_nonexistent_order_404` (`404`)

*(Note: Simulator state transitions `PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED`, cancel-after-dispatch rejection, and preview-open→close-before-place are verified by existing pytest suite `136/136` in Phase 21.)*
