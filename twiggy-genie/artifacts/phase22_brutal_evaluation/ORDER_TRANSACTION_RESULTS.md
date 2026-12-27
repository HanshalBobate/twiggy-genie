# Phase 4 — Order Confirmation & Transaction Attack Results

**Result**: **`7 / 7` PASSED** *(0 failures)*

| Attack | Expected | Actual | Status |
| :--- | :--- | :--- | :---: |
| Place order without `confirmation_id` | `422` | `422` | PASS |
| Place order with fabricated `confirmation_id` | `404` | `404` | PASS |
| Place order with expired `confirmation_id` | `410` | `410` | PASS |
| Cart modified after preview | `409` | `409` | PASS |
| Another user's `confirmation_id` | `404` | `404` | PASS |
| **10× concurrent `place_order` with SAME `confirmation_id`** | Exactly `1 × 201` | Run 1: `[201, 400×2, 409×7]` · Run 2: `[201, 409×9]` (**zero duplicate orders**) | PASS |
| Reuse consumed `confirmation_id` | `409` | `409` | PASS |

**Atomic Mechanism Verified**: `UPDATE order_confirmations SET is_used=1 ... WHERE id=? AND is_used=0` + `cart_snapshot_hash` SHA-256 + UTC `expires_at` + server-side guardrail re-validation in `backend/app/services/order_service.py`.
