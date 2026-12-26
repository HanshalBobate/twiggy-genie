# Phase 12 Commerce Audit (`PHASE12_AUDIT.md`)

## Existing Capabilities Inspected
- **`Restaurant` (`models/restaurant.py`)**: Has `open_hours`, `is_open`, `lat`, `lng`, `rating`, `price_band`. Lacks explicit operational suspension/busy/timezone metadata (defaults to `Asia/Kolkata`).
- **`Dish` (`models/restaurant.py`)**: No stock, reservation, or sold quantity tracking.
- **`Cart` / `CartItem` (`models/commerce.py`)**: Hardened in Phase 9 with `unique(user_id)`, `unique(cart_id, dish_id)`, and atomic quantity updates.
- **`Order` / `OrderConfirmation` / `OrderStatusHistory` (`models/commerce.py`)**: Atomic single-use confirmation claim verified safe under 10-thread concurrency. Lacks `Idempotency-Key` support across retries.
- **`order_simulator.py`**: Strict `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (+ `CANCELLED`). Lacks `READY_FOR_PICKUP`, `REJECTED`, and inventory hooks.
- **`delivery.py`**: Haversine + deterministic fallback ETA. Lacks queue delay, delivery partner tracking, and ETA history.

## Additions in Phase 12
1. `backend/app/inventory/`: restaurant-specific simulated inventory (`dish_inventory`) + immutable `inventory_ledger` + atomic `reserve` / `release` / `commit`.
2. `backend/app/logistics/`: simulated `delivery_partners`, `order_eta_history`, dynamic ETA engine, and admin-only simulation/failure-injection API (`/api/admin/operations/*`).
3. `order_idempotency_keys` + `Idempotency-Key` handling in `order_service.py` / `api/orders.py`.
4. Extended state machine supporting `READY_FOR_PICKUP` and `REJECTED` (backward-compatible with existing tests).
5. Protected `/admin/operations` Next.js dashboard.
