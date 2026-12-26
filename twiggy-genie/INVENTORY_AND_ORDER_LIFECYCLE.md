# Inventory & Order Lifecycle (`INVENTORY_AND_ORDER_LIFECYCLE.md`)

## Order State Machine
```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> READY_FOR_PICKUP
    PREPARING --> OUT_FOR_DELIVERY
    READY_FOR_PICKUP --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    PREPARING --> CANCELLED
    PLACED --> REJECTED
    ACCEPTED --> REJECTED
```

## Inventory Lifecycle (`is_simulated=True`)
1. **Reserve**: On `place_order`, `available_qty -= qty`, `reserved_qty += qty` atomically (`WHERE available_qty >= qty`). Logged in `inventory_ledger` as `reserve`.
2. **Release**: On `cancel_order` or `reject_order`, `reserved_qty -= qty`, `available_qty += qty`. Logged as `release`.
3. **Commit**: On `DELIVERED`, `reserved_qty -= qty`, `sold_qty += qty`. Logged as `commit`.
