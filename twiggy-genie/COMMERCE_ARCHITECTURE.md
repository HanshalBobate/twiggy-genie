# Commerce Architecture (`COMMERCE_ARCHITECTURE.md`)

```mermaid
flowchart LR
    API["Orders API (/api/orders/place)"] --> Idem["OrderIdempotencyKey (user_id + key)"]
    API --> Inv["inventory/service.py (atomic UPDATE reserve)"]
    API --> Sim["order_simulator.py (strict state machine)"]
    Sim --> Log["logistics/service.py (DeliveryPartner + OrderETAHistory)"]
    Log --> Ops["/api/admin/operations/* (require_admin)"]
    Ops --> UI["/admin/operations (Next.js)"]
```

## SQLite Concurrency Reality
- Atomic conditional SQL `UPDATE` statements (`WHERE available_qty >= :qty`, `WHERE is_used IS FALSE`) prevent overselling and duplicate order placement across concurrent threads on SQLite with `WAL` and `busy_timeout=5000`.
- For multi-node horizontal scaling, migrate `DATABASE_URL` to PostgreSQL (SQLite remains single-writer by design).
