from fastapi import APIRouter, Depends, Header, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.commerce import Order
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
