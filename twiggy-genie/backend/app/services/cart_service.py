from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.guardrails.validators import validate_budget, validate_dish_for_profile
from app.models.commerce import Cart, CartItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.delivery import is_within_open_hours


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if cart is not None:
        return cart
    cart = Cart(user_id=user.id)
    db.add(cart)
    try:
        db.commit()
        db.refresh(cart)
        return cart
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Cart).where(Cart.user_id == user.id))
        if existing is None:
            raise
        return existing


def calculate_cart_subtotal_paise(cart: Cart) -> int:
    return sum(item.dish.price_paise * item.quantity for item in cart.items if item.dish is not None)


def add_item_to_cart(db: Session, user: User, dish_id: str, quantity: int) -> Cart:
    if quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quantity must be greater than 0.",
        )

    dish = db.get(Dish, dish_id)
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish {dish_id!r} not found.",
        )

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add items from a closed or unavailable restaurant.",
        )
    if settings.enforce_open_hours and not is_within_open_hours(restaurant.open_hours):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant is outside opening hours ({restaurant.open_hours}, Asia/Kolkata).",
        )

    validate_dish_for_profile(user.profile, dish)

    cart = get_or_create_cart(db, user)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cart already contains items from restaurant {cart.restaurant_id!r}. "
                "Clear the cart before ordering from another restaurant."
            ),
        )

    existing_item = next((i for i in cart.items if i.dish_id == dish_id), None)
    current_subtotal = calculate_cart_subtotal_paise(cart)
    projected_subtotal = current_subtotal + (dish.price_paise * quantity)
    projected_total = projected_subtotal + settings.delivery_fee_paise
    if user.profile is not None:
        validate_budget(user.profile.budget_paise, projected_total)

    cart.restaurant_id = dish.restaurant_id
    if existing_item is not None:
        db.execute(
            update(CartItem)
            .where(CartItem.id == existing_item.id)
            .values(quantity=CartItem.quantity + quantity)
        )
        db.commit()
    else:
        db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=quantity))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
            if cart is None:
                raise
            db.execute(
                update(CartItem)
                .where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
                .values(quantity=CartItem.quantity + quantity)
            )
            db.commit()
    db.refresh(cart)
    return cart


def update_cart_item(db: Session, user: User, item_id: int, quantity: int) -> Cart:
    if quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quantity must be greater than 0.",
        )

    cart = get_or_create_cart(db, user)
    item = db.get(CartItem, item_id)
    if item is None or item.cart_id != cart.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cart item {item_id} not found.",
        )

    other_subtotal = sum(
        i.dish.price_paise * i.quantity for i in cart.items if i.id != item_id and i.dish is not None
    )
    projected_subtotal = other_subtotal + (item.dish.price_paise * quantity)
    projected_total = projected_subtotal + settings.delivery_fee_paise
    if user.profile is not None:
        validate_budget(user.profile.budget_paise, projected_total)

    item.quantity = quantity
    db.commit()
    db.refresh(cart)
    return cart


def remove_cart_item(db: Session, user: User, item_id: int) -> Cart:
    cart = get_or_create_cart(db, user)
    item = db.get(CartItem, item_id)
    if item is None or item.cart_id != cart.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cart item {item_id} not found.",
        )

    db.delete(item)
    db.flush()
    db.refresh(cart)
    if not cart.items:
        cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return cart


def clear_cart(db: Session, user: User) -> Cart:
    cart = get_or_create_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return cart
