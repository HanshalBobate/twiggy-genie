import asyncio
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.commerce import Order, OrderRating
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.commerce import (
    CartItemOut,
    OrderCancelRequest,
    OrderOut,
    OrderPlaceRequest,
    OrderPreviewOut,
    OrderPreviewRequest,
    OrderStatusHistoryOut,
    OrderTrackOut,
    RestaurantOut,
)
from app.services.order_service import (
    cancel_order,
    get_user_order,
    place_order,
    preview_order,
)
from app.services.order_simulator import step_order_lifecycle

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=OrderPreviewOut)
def preview_user_order(
    payload: OrderPreviewRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewOut:
    user_lat = payload.user_lat if payload else None
    user_lng = payload.user_lng if payload else None
    confirmation, restaurant, cart, warnings = preview_order(
        db, current_user, user_lat=user_lat, user_lng=user_lng
    )
    items = [
        CartItemOut(
            id=item.id,
            dish_id=item.dish_id,
            dish_name=item.dish.name,
            unit_price_paise=item.dish.price_paise,
            quantity=item.quantity,
            line_total_paise=item.dish.price_paise * item.quantity,
        )
        for item in cart.items
        if item.dish is not None
    ]
    return OrderPreviewOut(
        confirmation_id=confirmation.confirmation_code,
        expires_at=confirmation.expires_at,
        restaurant=RestaurantOut.model_validate(restaurant),
        items=items,
        subtotal_paise=confirmation.subtotal_paise,
        delivery_fee_paise=confirmation.delivery_fee_paise,
        total_paise=confirmation.total_paise,
        estimated_delivery_minutes=confirmation.estimated_delivery_minutes,
        warnings=warnings,
    )


@router.post("/place", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_user_order(
    payload: OrderPlaceRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    return place_order(
        db,
        current_user,
        confirmation_code=payload.confirmation_id,
        delivery_address=payload.delivery_address,
        confirm_high_value=payload.confirm_high_value,
        idempotency_key=idempotency_key,
    )


@router.get("", response_model=list[OrderOut])
def list_user_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Order]:
    return list(
        db.scalars(
            select(Order)
            .where(Order.user_id == current_user.id)
            .order_by(Order.created_at.desc())
        ).all()
    )


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    return get_user_order(db, current_user, order_id)


@router.get("/{order_id}/track", response_model=OrderTrackOut)
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderTrackOut:
    order = get_user_order(db, current_user, order_id)
    restaurant = db.get(Restaurant, order.restaurant_id) if order.restaurant_id else None
    return OrderTrackOut(
        order=OrderOut.model_validate(order),
        restaurant=RestaurantOut.model_validate(restaurant) if restaurant else None,
        status_history=[
            OrderStatusHistoryOut.model_validate(h) for h in order.status_history
        ],
    )


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_user_order(
    order_id: int,
    payload: OrderCancelRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Order:
    reason = payload.reason if payload else None
    return cancel_order(db, current_user, order_id, reason=reason)


class OrderRatingIn(BaseModel):
    delivery_person_rating: int = Field(ge=1, le=5)
    restaurant_rating: int = Field(ge=1, le=5)
    app_rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=500)


class OrderRatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    delivery_person_rating: int
    restaurant_rating: int
    app_rating: int
    comment: str | None


@router.get("/{order_id}/rating", response_model=OrderRatingOut | None)
def get_order_rating(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRating | None:
    order = get_user_order(db, current_user, order_id)
    return db.scalar(select(OrderRating).where(OrderRating.order_id == order.id))


@router.post("/{order_id}/rating", response_model=OrderRatingOut)
def submit_order_rating(
    order_id: int,
    payload: OrderRatingIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderRating:
    order = get_user_order(db, current_user, order_id)
    if order.status != "DELIVERED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Orders can only be rated after successful delivery.",
        )
    existing = db.scalar(select(OrderRating).where(OrderRating.order_id == order.id))
    clean_comment = payload.comment.strip() if payload.comment else None
    if existing is not None:
        existing.delivery_person_rating = payload.delivery_person_rating
        existing.restaurant_rating = payload.restaurant_rating
        existing.app_rating = payload.app_rating
        existing.comment = clean_comment or None
        db.commit()
        db.refresh(existing)
        return existing

    rating = OrderRating(
        order_id=order.id,
        user_id=current_user.id,
        delivery_person_rating=payload.delivery_person_rating,
        restaurant_rating=payload.restaurant_rating,
        app_rating=payload.app_rating,
        comment=clean_comment or None,
    )
    db.add(rating)
    db.commit()
    db.refresh(rating)
    return rating


@router.post("/{order_id}/simulate-step", response_model=OrderTrackOut)
def simulate_next_order_step(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderTrackOut:
    """Advance an owned order one step in the simulated lifecycle (demo-friendly)."""
    order = get_user_order(db, current_user, order_id)
    updated = step_order_lifecycle(
        db,
        order,
        note="Simulated lifecycle advance triggered from demo controls.",
    )
    restaurant = db.get(Restaurant, updated.restaurant_id) if updated.restaurant_id else None
    return OrderTrackOut(
        order=OrderOut.model_validate(updated),
        restaurant=RestaurantOut.model_validate(restaurant) if restaurant else None,
        status_history=[
            OrderStatusHistoryOut.model_validate(h) for h in updated.status_history
        ],
    )


@router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: int,
    max_events: int = Query(default=120, ge=1, le=600),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-Sent Events stream pushing simulated order lifecycle updates live."""
    # Verify ownership immediately before opening stream
    initial_order = get_user_order(db, current_user, order_id)
    user_id = current_user.id
    bind = db.get_bind()

    def _snapshot(session: Session) -> dict | None:
        o = session.get(Order, order_id)
        if not o or o.user_id != user_id:
            return None
        rest = session.get(Restaurant, o.restaurant_id) if o.restaurant_id else None
        return {
            "order": OrderOut.model_validate(o).model_dump(mode="json"),
            "restaurant": RestaurantOut.model_validate(rest).model_dump(mode="json") if rest else None,
            "status_history": [
                OrderStatusHistoryOut.model_validate(h).model_dump(mode="json")
                for h in o.status_history
            ],
            "is_simulated": True,
        }

    initial_payload = _snapshot(db)
    terminal_states = {"DELIVERED", "CANCELLED", "REJECTED", "DELIVERY_FAILED"}
    initial_status = initial_order.status

    async def event_gen():
        last_key = (initial_status, len(initial_payload["status_history"]) if initial_payload else 0)
        yield f"event: order_status\ndata: {json.dumps(initial_payload)}\n\n"
        if initial_status in terminal_states:
            return

        sent = 1
        while sent < max_events:
            await asyncio.sleep(1.5)
            try:
                from sqlalchemy.orm import Session as _SASession
                with _SASession(bind) as poll_db:
                    snap = _snapshot(poll_db)
            except Exception:
                break
            if not snap:
                break
            curr_status = snap["order"]["status"]
            curr_key = (curr_status, len(snap["status_history"]))
            if curr_key != last_key:
                last_key = curr_key
                sent += 1
                yield f"event: order_status\ndata: {json.dumps(snap)}\n\n"
                if curr_status in terminal_states:
                    return
            else:
                yield ": keepalive\n\n"
                sent += 1

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
