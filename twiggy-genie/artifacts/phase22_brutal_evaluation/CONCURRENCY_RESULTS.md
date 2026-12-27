# Phase 7 — Concurrency, Inventory & Idempotency Results

**Result**: **`6 / 6` PASSED** *(0 failures)*

| Test | Parameters | Actual Result | Status |
| :--- | :--- | :--- | :---: |
| Last-unit inventory race | `stock=1`, `5` distinct users racing `place_order` | `[409, 409, 409, 409, 201]` — **exactly 1 winner, 0 oversells** | PASS |
| Simultaneous same-dish adds | `10` parallel `POST /api/cart/items` (`qty=1`) | `10 × 200`, final `qty = 10` — **0 lost updates** | PASS |
| Simultaneous different-dish adds | `5` parallel distinct dishes (same restaurant) | `5 × 200`, `5` items in cart | PASS |
| Idempotency key replay (same payload) | Same `Idempotency-Key` sent twice | `r1=201/id=2`, `r2=201/id=2` — **same order returned** | PASS |
| Idempotency key conflict (diff payload) | Same key, different `delivery_address` | `409 Conflict` | PASS |
| Final disposable DB integrity | `PRAGMA foreign_key_check` + `dish_inventory` | `fk=0`, `inv=(avail=0, reserved=1, sold=0)` | PASS |
