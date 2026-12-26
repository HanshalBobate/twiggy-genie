from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.inventory.models import DishInventory
from app.inventory.service import seed_simulated_inventory
from app.logistics.models import DeliveryPartner
from app.logistics.service import (
    assign_delivery_partner,
    compute_dynamic_eta,
    finalize_order_delivery,
    reject_order,
    seed_simulated_partners,
)
from app.models.commerce import Order
from app.models.restaurant import Restaurant
from app.models.user import User
from app.observability.router import require_admin
from app.services.order_simulator import step_order_lifecycle

router = APIRouter(prefix="/api/admin/operations", tags=["admin-operations"])


class SimulateFailureRequest(BaseModel):
    failure_type: str  # "reject_order" | "delay_prep"
    reason: str | None = None
    delay_minutes: int = 15


@router.get("/overview")
def operations_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    orders = list(db.scalars(select(Order).limit(5000)).all())
    by_status: dict[str, int] = {}
    for o in orders:
        by_status[o.status] = by_status.get(o.status, 0) + 1

    active_orders = sum(
        v for k, v in by_status.items() if k not in {"DELIVERED", "CANCELLED", "REJECTED"}
    )
    open_rests = db.scalar(select(func.count()).select_from(Restaurant).where(Restaurant.is_open.is_(True))) or 0
    closed_rests = db.scalar(select(func.count()).select_from(Restaurant).where(Restaurant.is_open.is_(False))) or 0
    low_stock = db.scalar(select(func.count()).select_from(DishInventory).where(DishInventory.status == "low_stock")) or 0
    unavailable_stock = db.scalar(select(func.count()).select_from(DishInventory).where(DishInventory.status == "unavailable")) or 0
    total_reserved = db.scalar(select(func.coalesce(func.sum(DishInventory.reserved_qty), 0))) or 0

    partners = list(db.scalars(select(DeliveryPartner)).all())
    avail_partners = sum(1 for p in partners if p.status == "available")

    return {
        "active_orders": active_orders,
        "orders_by_status": by_status,
        "restaurants_open": open_rests,
        "restaurants_closed": closed_rests,
        "low_stock_dishes": low_stock,
        "unavailable_dishes": unavailable_stock,
        "total_reserved_units": int(total_reserved),
        "delivery_partners_total": len(partners),
        "delivery_partners_available": avail_partners,
        "is_simulated": True,
    }


@router.post("/inventory/seed")
def seed_inventory(
    default_qty: int = Query(default=20, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    added = seed_simulated_inventory(db, default_qty=default_qty)
    return {"seeded_rows": added, "default_qty": default_qty, "is_simulated": True}


@router.post("/partners/seed")
def seed_partners(
    count: int = Query(default=8, ge=1, le=50),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    added = seed_simulated_partners(db, count=count)
    return {"seeded_partners": added, "is_simulated": True}


@router.post("/orders/{order_id}/step")
def step_order(
    order_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    updated = step_order_lifecycle(db, order, note="Advanced by operations simulator")
    if updated.status == "READY_FOR_PICKUP":
        try:
            assign_delivery_partner(db, updated)
        except HTTPException:
            pass
    elif updated.status == "DELIVERED":
        finalize_order_delivery(db, updated)
    return {"order_id": updated.id, "status": updated.status, "is_simulated": True}


@router.post("/orders/{order_id}/simulate-failure")
def simulate_failure(
    order_id: int,
    payload: SimulateFailureRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if payload.failure_type == "reject_order":
        updated = reject_order(db, order, reason=payload.reason or "Simulated restaurant rejection")
        return {"order_id": updated.id, "status": updated.status, "failure_type": "reject_order"}
    if payload.failure_type == "delay_prep":
        eta = compute_dynamic_eta(
            db,
            order,
            queue_delay_minutes=payload.delay_minutes,
            note=payload.reason or "Simulated preparation delay",
        )
        return {"order_id": order.id, "status": order.status, "failure_type": "delay_prep", "eta": eta}

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported failure_type: {payload.failure_type!r}",
    )
