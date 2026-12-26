from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.inventory.service import commit_reserved_to_sold, release_stock_atomic
from app.logistics.models import DeliveryPartner, OrderETAHistory
from app.models.commerce import Order, OrderStatusHistory
from app.services.delivery import calculate_delivery_eta


def seed_simulated_partners(db: Session, count: int = 8) -> int:
    existing_ids = set(db.scalars(select(DeliveryPartner.id)).all())
    areas = ["Central", "Indiranagar", "Koramangala", "HSR", "Whitefield", "Andheri", "Bandra", "CP"]
    added = 0
    for i in range(1, count + 1):
        pid = f"DP{i:03d}"
        if pid in existing_ids:
            continue
        db.add(
            DeliveryPartner(
                id=pid,
                name=f"Simulated Rider {i}",
                status="available",
                simulated_area=areas[(i - 1) % len(areas)],
                is_simulated=True,
            )
        )
        added += 1
    if added:
        db.commit()
    return added


def compute_dynamic_eta(
    db: Session,
    order: Order,
    base_prep_minutes: int = 15,
    queue_delay_minutes: int | None = None,
    record_history: bool = True,
    note: str | None = None,
) -> dict[str, Any]:
    """Deterministic simulated dynamic ETA based on prep + active restaurant queue + travel."""
    if queue_delay_minutes is None:
        active_at_rest = (
            db.scalar(
                select(func.count())
                .select_from(Order)
                .where(
                    Order.restaurant_id == order.restaurant_id,
                    Order.status.in_(["PLACED", "ACCEPTED", "PREPARING"]),
                )
            )
            or 0
        )
        queue_delay_minutes = max(0, (active_at_rest - 1) * 3)

    base = calculate_delivery_eta(base_prep_minutes, None, None)
    travel = base.estimated_travel_minutes
    total = base.prep_minutes + queue_delay_minutes + travel

    if record_history:
        db.add(
            OrderETAHistory(
                order_id=order.id,
                eta_minutes=total,
                prep_minutes=base.prep_minutes,
                queue_delay_minutes=queue_delay_minutes,
                travel_minutes=travel,
                source="simulated_dynamic",
                note=note,
            )
        )
        order.estimated_delivery_minutes = total
        db.commit()

    return {
        "order_id": order.id,
        "eta_minutes": total,
        "prep_minutes": base.prep_minutes,
        "queue_delay_minutes": queue_delay_minutes,
        "travel_minutes": travel,
        "is_simulated": True,
    }


def assign_delivery_partner(db: Session, order: Order) -> DeliveryPartner:
    partner = db.scalar(
        select(DeliveryPartner)
        .where(DeliveryPartner.status == "available")
        .order_by(DeliveryPartner.id)
    )
    if partner is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No simulated delivery partner currently available.",
        )
    partner.status = "busy"
    partner.current_order_id = order.id
    partner.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(partner)
    return partner


def release_delivery_partner(db: Session, order_id: int) -> None:
    partner = db.scalar(
        select(DeliveryPartner).where(DeliveryPartner.current_order_id == order_id)
    )
    if partner is not None:
        partner.status = "available"
        partner.current_order_id = None
        partner.updated_at = datetime.now(timezone.utc)


def reject_order(db: Session, order: Order, reason: str = "Rejected by restaurant") -> Order:
    if order.status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reject order in state {order.status!r}.",
        )
    order.status = "REJECTED"
    order.cancelled_at = datetime.now(timezone.utc)
    order.cancellation_reason = reason
    if order.restaurant_id:
        for item in order.items:
            if item.dish_id:
                release_stock_atomic(db, order.restaurant_id, item.dish_id, item.quantity, order.id, note=reason)
    release_delivery_partner(db, order.id)
    db.add(OrderStatusHistory(order_id=order.id, status="REJECTED", note=reason))
    db.commit()
    db.refresh(order)
    return order


def finalize_order_delivery(db: Session, order: Order) -> None:
    if order.restaurant_id:
        for item in order.items:
            if item.dish_id:
                commit_reserved_to_sold(db, order.restaurant_id, item.dish_id, item.quantity, order.id)
    release_delivery_partner(db, order.id)
    db.commit()
