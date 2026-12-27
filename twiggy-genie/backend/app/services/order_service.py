import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.guardrails.validators import (
    get_high_value_warnings,
    validate_budget,
    validate_dish_for_profile,
)
from app.inventory.service import release_stock_atomic, reserve_stock_atomic
from app.logistics.models import OrderIdempotencyKey
from app.logistics.service import release_delivery_partner
from app.models.commerce import (
    Cart,
    CartItem,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
)
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.cart_service import calculate_cart_subtotal_paise, get_or_create_cart
from app.services.delivery import calculate_delivery_eta, is_within_open_hours

CANCELLABLE_STATES = {"PLACED", "ACCEPTED", "PREPARING"}


def compute_cart_snapshot_hash(cart: Cart) -> str:
    items_payload = sorted(
        [
            (item.dish_id, item.quantity, item.dish.price_paise)
            for item in cart.items
            if item.dish is not None
        ],
        key=lambda x: x[0],
    )
    raw = json.dumps(
        {"restaurant_id": cart.restaurant_id, "items": items_payload},
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _validate_cart_for_checkout(
    db: Session,
    user: User,
    cart: Cart,
) -> tuple[Restaurant, int, int, int]:
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty.",
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Restaurant is closed or unavailable.",
        )
    if settings.enforce_open_hours and not is_within_open_hours(restaurant.open_hours):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant is outside opening hours ({restaurant.open_hours}, Asia/Kolkata).",
        )

    for item in cart.items:
        if item.dish is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish {item.dish_id!r} is no longer available.",
            )
        validate_dish_for_profile(user.profile, item.dish)

    subtotal_paise = calculate_cart_subtotal_paise(cart)
    delivery_fee_paise = settings.delivery_fee_paise
    total_paise = subtotal_paise + delivery_fee_paise

    if user.profile is not None:
        validate_budget(user.profile.budget_paise, total_paise)

    return restaurant, subtotal_paise, delivery_fee_paise, total_paise


def preview_order(
    db: Session,
    user: User,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> tuple[OrderConfirmation, Restaurant, Cart, list[str]]:
    cart = get_or_create_cart(db, user)
    restaurant, subtotal_paise, delivery_fee_paise, total_paise = _validate_cart_for_checkout(
        db, user, cart
    )

    eff_lat = user_lat if user_lat is not None else (user.profile.lat if user.profile else None)
    eff_lng = user_lng if user_lng is not None else (user.profile.lng if user.profile else None)
    max_prep = max((item.dish.prep_minutes or 15) for item in cart.items)
    eta = calculate_delivery_eta(
        prep_minutes=max_prep,
        rest_lat=restaurant.lat,
        rest_lng=restaurant.lng,
        user_lat=eff_lat,
        user_lng=eff_lng,
    )

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        confirmation_code=secrets.token_urlsafe(32),
        cart_snapshot_hash=compute_cart_snapshot_hash(cart),
        subtotal_paise=subtotal_paise,
        delivery_fee_paise=delivery_fee_paise,
        total_paise=total_paise,
        estimated_delivery_minutes=eta.estimated_delivery_minutes,
        expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=settings.confirmation_expire_minutes),
        is_used=False,
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    warnings = get_high_value_warnings(total_paise)
    return confirmation, restaurant, cart, warnings


def place_order(
    db: Session,
    user: User,
    confirmation_code: str,
    delivery_address: str | None = None,
    confirm_high_value: bool = False,
    idempotency_key: str | None = None,
) -> Order:
    idem_hash: str | None = None
    if idempotency_key:
        idem_hash = hashlib.sha256(
            json.dumps(
                {
                    "confirmation_code": confirmation_code,
                    "delivery_address": delivery_address,
                    "confirm_high_value": confirm_high_value,
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        existing_idem = db.scalar(
            select(OrderIdempotencyKey).where(
                OrderIdempotencyKey.user_id == user.id,
                OrderIdempotencyKey.idempotency_key == idempotency_key,
            )
        )
        if existing_idem is not None:
            if existing_idem.request_hash != idem_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency-Key already used with a different request payload.",
                )
            existing_order = db.get(Order, existing_idem.order_id)
            if existing_order is not None:
                return existing_order

    confirmation = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.confirmation_code == confirmation_code,
            OrderConfirmation.user_id == user.id,
        )
    )
    if confirmation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid confirmation ID.",
        )

    if confirmation.is_used:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation ID has already been used.",
        )

    expires_at = confirmation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Confirmation ID has expired. Please preview your order again.",
        )

    cart = get_or_create_cart(db, user)
    restaurant, subtotal_paise, delivery_fee_paise, total_paise = _validate_cart_for_checkout(
        db, user, cart
    )

    if compute_cart_snapshot_hash(cart) != confirmation.cart_snapshot_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart has been modified since preview. Please preview your order again.",
        )

    if total_paise != confirmation.total_paise:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order total has changed since preview. Please preview your order again.",
        )

    if total_paise > settings.high_value_order_threshold_paise and not confirm_high_value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Order exceeds ₹2,000 and requires explicit confirm_high_value=true.",
        )

    # Snapshot items before atomic cart claim so concurrent orders with different
    # confirmation codes for the SAME cart can NEVER both succeed.
    cart_items_snapshot = [
        (item.dish_id, item.dish.name, item.dish.price_paise, item.quantity)
        for item in cart.items
        if item.dish is not None
    ]
    expected_item_count = len(cart_items_snapshot)

    # Atomic single-use claim to prevent concurrent duplicate placement
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation ID has already been consumed.",
        )

    # Atomic cart item consumption prevents two different confirmations from double-ordering one cart
    del_res = db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    if del_res.rowcount != expected_item_count:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart has already been consumed or modified by another request. Please preview again.",
        )

    # Invalidate any other unused confirmations generated for this same cart
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.id != confirmation.id,
            OrderConfirmation.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        status="PLACED",
        subtotal_paise=subtotal_paise,
        delivery_fee_paise=delivery_fee_paise,
        total_paise=total_paise,
        estimated_delivery_minutes=confirmation.estimated_delivery_minutes,
        delivery_address=delivery_address,
    )
    db.add(order)
    db.flush()

    # Atomic inventory reservation (when dish is tracked in dish_inventory)
    for dish_id, _dname, _dprice, qty in cart_items_snapshot:
        reserve_stock_atomic(
            db,
            restaurant_id=restaurant.id,
            dish_id=dish_id,
            quantity=qty,
            order_id=order.id,
            auto_commit=False,
        )

    for dish_id, dname, dprice, qty in cart_items_snapshot:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish_id,
                dish_name=dname,
                unit_price_paise=dprice,
                quantity=qty,
            )
        )

    if idempotency_key and idem_hash:
        db.add(
            OrderIdempotencyKey(
                user_id=user.id,
                idempotency_key=idempotency_key,
                request_hash=idem_hash,
                order_id=order.id,
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="PLACED",
            note="Order placed successfully.",
        )
    )

    confirmation.order_id = order.id
    cart.restaurant_id = None

    db.commit()
    db.refresh(order)
    return order


def get_user_order(db: Session, user: User, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found.",
        )
    return order


def cancel_order(
    db: Session,
    user: User,
    order_id: int,
    reason: str | None = None,
) -> Order:
    order = get_user_order(db, user, order_id)
    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is already cancelled.",
        )
    if order.status not in CANCELLABLE_STATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order cannot be cancelled in state {order.status!r}.",
        )

    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancelled_at = now
    order.cancellation_reason = reason or "Cancelled by user"
    if order.restaurant_id:
        for item in order.items:
            if item.dish_id:
                release_stock_atomic(
                    db,
                    order.restaurant_id,
                    item.dish_id,
                    item.quantity,
                    order.id,
                    note=order.cancellation_reason,
                )
    release_delivery_partner(db, order.id)
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            note=order.cancellation_reason,
        )
    )
    db.commit()
    db.refresh(order)
    return order
