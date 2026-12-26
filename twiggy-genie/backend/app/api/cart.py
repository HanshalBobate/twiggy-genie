from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.commerce import Cart
from app.models.user import User
from app.schemas.commerce import (
    CartItemAddRequest,
    CartItemOut,
    CartItemUpdateRequest,
    CartOut,
)
from app.services.cart_service import (
    add_item_to_cart,
    calculate_cart_subtotal_paise,
    clear_cart,
    get_or_create_cart,
    remove_cart_item,
    update_cart_item,
)

router = APIRouter(prefix="/api/cart", tags=["cart"])


def _to_cart_out(cart: Cart) -> CartOut:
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
    return CartOut(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        items=items,
        subtotal_paise=calculate_cart_subtotal_paise(cart),
    )


@router.get("", response_model=CartOut)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = get_or_create_cart(db, current_user)
    return _to_cart_out(cart)


@router.post("/items", response_model=CartOut)
def add_cart_item(
    payload: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = add_item_to_cart(db, current_user, payload.dish_id, payload.quantity)
    return _to_cart_out(cart)


@router.patch("/items/{item_id}", response_model=CartOut)
def patch_cart_item(
    item_id: int,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = update_cart_item(db, current_user, item_id, payload.quantity)
    return _to_cart_out(cart)


@router.delete("/items/{item_id}", response_model=CartOut)
def delete_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = remove_cart_item(db, current_user, item_id)
    return _to_cart_out(cart)


@router.delete("", response_model=CartOut)
def delete_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    cart = clear_cart(db, current_user)
    return _to_cart_out(cart)
