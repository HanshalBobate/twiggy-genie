from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.inventory.models import DishInventory, InventoryLedger
from app.models.restaurant import Dish


def _compute_status(available_qty: int, low_stock_threshold: int) -> str:
    if available_qty <= 0:
        return "unavailable"
    if available_qty <= low_stock_threshold:
        return "low_stock"
    return "available"


def seed_simulated_inventory(
    db: Session,
    default_qty: int = 20,
    low_stock_threshold: int = 5,
) -> int:
    """Idempotently seed clearly-labeled simulated inventory for dishes missing a row."""
    existing = {
        (r[0], r[1])
        for r in db.execute(select(DishInventory.restaurant_id, DishInventory.dish_id)).all()
    }
    dishes = list(db.scalars(select(Dish)).all())
    added = 0
    for d in dishes:
        key = (d.restaurant_id, d.id)
        if key in existing:
            continue
        inv = DishInventory(
            restaurant_id=d.restaurant_id,
            dish_id=d.id,
            available_qty=default_qty,
            reserved_qty=0,
            sold_qty=0,
            low_stock_threshold=low_stock_threshold,
            status=_compute_status(default_qty, low_stock_threshold),
            is_simulated=True,
        )
        db.add(inv)
        added += 1
    if added:
        db.commit()
    return added


def reserve_stock_atomic(
    db: Session,
    restaurant_id: str,
    dish_id: str,
    quantity: int,
    order_id: int | None = None,
    auto_commit: bool = False,
) -> bool:
    """Atomically reserve stock if an inventory record exists.

    Returns True if reserved (or if no inventory record tracks this dish).
    Raises HTTP 409 if inventory exists but available_qty < quantity.
    """
    inv = db.scalar(
        select(DishInventory).where(
            DishInventory.restaurant_id == restaurant_id,
            DishInventory.dish_id == dish_id,
        )
    )
    if inv is None:
        return True

    now = datetime.now(timezone.utc)
    result = db.execute(
        update(DishInventory)
        .where(
            DishInventory.id == inv.id,
            DishInventory.available_qty >= quantity,
        )
        .values(
            available_qty=DishInventory.available_qty - quantity,
            reserved_qty=DishInventory.reserved_qty + quantity,
            updated_at=now,
        )
    )
    if result.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient inventory for dish {dish_id!r}.",
        )

    db.refresh(inv)
    inv.status = _compute_status(inv.available_qty, inv.low_stock_threshold)
    db.add(
        InventoryLedger(
            inventory_id=inv.id,
            order_id=order_id,
            event_type="reserve",
            delta_available=-quantity,
            delta_reserved=quantity,
            delta_sold=0,
            note="Reserved at order placement (simulated inventory)",
        )
    )
    if auto_commit:
        db.commit()
    return True


def release_stock_atomic(
    db: Session,
    restaurant_id: str,
    dish_id: str,
    quantity: int,
    order_id: int | None = None,
    note: str = "Released on cancellation/rejection",
) -> None:
    inv = db.scalar(
        select(DishInventory).where(
            DishInventory.restaurant_id == restaurant_id,
            DishInventory.dish_id == dish_id,
        )
    )
    if inv is None:
        return
    result = db.execute(
        update(DishInventory)
        .where(
            DishInventory.id == inv.id,
            DishInventory.reserved_qty >= quantity,
        )
        .values(
            available_qty=DishInventory.available_qty + quantity,
            reserved_qty=DishInventory.reserved_qty - quantity,
            updated_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount == 1:
        db.refresh(inv)
        inv.status = _compute_status(inv.available_qty, inv.low_stock_threshold)
        db.add(
            InventoryLedger(
                inventory_id=inv.id,
                order_id=order_id,
                event_type="release",
                delta_available=quantity,
                delta_reserved=-quantity,
                delta_sold=0,
                note=note,
            )
        )


def commit_reserved_to_sold(
    db: Session,
    restaurant_id: str,
    dish_id: str,
    quantity: int,
    order_id: int | None = None,
) -> None:
    inv = db.scalar(
        select(DishInventory).where(
            DishInventory.restaurant_id == restaurant_id,
            DishInventory.dish_id == dish_id,
        )
    )
    if inv is None:
        return
    result = db.execute(
        update(DishInventory)
        .where(
            DishInventory.id == inv.id,
            DishInventory.reserved_qty >= quantity,
        )
        .values(
            reserved_qty=DishInventory.reserved_qty - quantity,
            sold_qty=DishInventory.sold_qty + quantity,
            updated_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount == 1:
        db.add(
            InventoryLedger(
                inventory_id=inv.id,
                order_id=order_id,
                event_type="commit",
                delta_available=0,
                delta_reserved=-quantity,
                delta_sold=quantity,
                note="Committed on order delivery",
            )
        )
