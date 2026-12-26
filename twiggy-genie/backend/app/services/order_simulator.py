from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderStatusHistory

LIFECYCLE_SEQUENCE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "READY_FOR_PICKUP",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

VALID_TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"ACCEPTED"},
    "ACCEPTED": {"PREPARING"},
    "PREPARING": {"READY_FOR_PICKUP", "OUT_FOR_DELIVERY"},
    "READY_FOR_PICKUP": {"OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
    "REJECTED": set(),
}


def advance_order_status(
    db: Session,
    order: Order,
    target_status: str,
    note: str | None = None,
) -> Order:
    if order.status in {"CANCELLED", "REJECTED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{order.status} orders cannot transition to another state.",
        )

    allowed = VALID_TRANSITIONS.get(order.status, set())
    if target_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid order transition from {order.status!r} to {target_status!r}.",
        )

    order.status = target_status
    db.add(OrderStatusHistory(order_id=order.id, status=target_status, note=note))
    db.commit()
    db.refresh(order)
    return order


def step_order_lifecycle(db: Session, order: Order, note: str | None = None) -> Order:
    if order.status in {"CANCELLED", "REJECTED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{order.status} orders cannot progress.",
        )
    if order.status == "DELIVERED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order is already DELIVERED.",
        )

    idx = LIFECYCLE_SEQUENCE.index(order.status)
    next_status = LIFECYCLE_SEQUENCE[idx + 1]
    return advance_order_status(db, order, next_status, note=note)
