"""Shared-link Group Orders API.

Allows a logged-in host to create a shareable room where friends add items
without needing an account. When ready, the host loads the group items into
their real cart where all server-side guardrails (diet, allergens, budget,
opening hours) and normal preview/confirm checkout are strictly enforced.
"""
from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, get_optional_user
from app.config import settings
from app.database import get_db
from app.models.group_order import GroupOrder, GroupOrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.cart_service import add_item_to_cart, get_or_create_cart
from app.services.delivery import is_within_open_hours

router = APIRouter(prefix="/api/group-orders", tags=["group-orders"])


class CreateGroupOrderRequest(BaseModel):
    title: str = Field(default="Group Order", min_length=1, max_length=120)
    restaurant_id: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=240)


class AddGroupItemRequest(BaseModel):
    participant_name: str = Field(..., min_length=1, max_length=80)
    dish_id: str = Field(..., min_length=1, max_length=60)
    quantity: int = Field(default=1, ge=1, le=20)
    participant_token: str | None = Field(default=None, max_length=64)


def _serialize_group_order(
    db: Session,
    group: GroupOrder,
    *,
    is_host: bool = False,
) -> dict[str, Any]:
    restaurant_info = None
    if group.restaurant_id:
        rest = db.get(Restaurant, group.restaurant_id)
        if rest:
            open_now = bool(rest.is_open) and (not settings.enforce_open_hours or is_within_open_hours(rest.open_hours))
            restaurant_info = {
                "id": rest.id,
                "name": rest.name,
                "city": rest.city,
                "cuisine": rest.cuisine,
                "rating": rest.rating,
                "open_hours": rest.open_hours,
                "is_open": open_now,
            }

    subtotal_paise = sum(it.unit_price_paise * it.quantity for it in group.items)
    delivery_fee_paise = settings.delivery_fee_paise if group.items else 0
    participants: dict[str, int] = {}
    items_out = []
    for it in group.items:
        line_total = it.unit_price_paise * it.quantity
        participants[it.participant_name] = participants.get(it.participant_name, 0) + line_total
        items_out.append(
            {
                "id": it.id,
                "participant_name": it.participant_name,
                "dish_id": it.dish_id,
                "dish_name": it.dish_name,
                "unit_price_paise": it.unit_price_paise,
                "quantity": it.quantity,
                "line_total_paise": line_total,
            }
        )

    return {
        "id": group.id,
        "share_code": group.share_code,
        "share_path": f"/group/{group.share_code}",
        "title": group.title,
        "note": group.note,
        "status": group.status,
        "is_host": is_host,
        "restaurant_id": group.restaurant_id,
        "restaurant": restaurant_info,
        "items": items_out,
        "participants": [
            {"name": name, "subtotal_paise": amt} for name, amt in participants.items()
        ],
        "participant_count": len(participants),
        "subtotal_paise": subtotal_paise,
        "delivery_fee_paise": delivery_fee_paise,
        "total_paise": subtotal_paise + delivery_fee_paise,
        "created_at": group.created_at.isoformat(),
        "updated_at": group.updated_at.isoformat(),
    }


def _get_group_by_code(db: Session, share_code: str) -> GroupOrder:
    group = db.scalar(select(GroupOrder).where(GroupOrder.share_code == share_code))
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group order not found.")
    return group


@router.post("", status_code=status.HTTP_201_CREATED)
def create_group_order(
    payload: CreateGroupOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    restaurant_id = payload.restaurant_id.strip() if payload.restaurant_id else None
    if restaurant_id:
        rest = db.get(Restaurant, restaurant_id)
        if not rest:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    code = secrets.token_urlsafe(9).replace("-", "").replace("_", "")[:12]
    while db.scalar(select(GroupOrder).where(GroupOrder.share_code == code)):
        code = secrets.token_urlsafe(9).replace("-", "").replace("_", "")[:12]

    group = GroupOrder(
        share_code=code,
        host_user_id=current_user.id,
        restaurant_id=restaurant_id,
        title=payload.title.strip(),
        note=payload.note.strip() if payload.note else None,
        status="OPEN",
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    return _serialize_group_order(db, group, is_host=True)


@router.get("")
def list_hosted_group_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    groups = db.scalars(
        select(GroupOrder)
        .where(GroupOrder.host_user_id == current_user.id)
        .order_by(GroupOrder.created_at.desc())
        .limit(20)
    ).all()
    return [_serialize_group_order(db, g, is_host=True) for g in groups]


@router.get("/{share_code}")
def get_group_order(
    share_code: str,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    group = _get_group_by_code(db, share_code)
    is_host = bool(current_user and current_user.id == group.host_user_id)
    return _serialize_group_order(db, group, is_host=is_host)


@router.post("/{share_code}/items", status_code=status.HTTP_201_CREATED)
def add_group_order_item(
    share_code: str,
    payload: AddGroupItemRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    group = _get_group_by_code(db, share_code)
    if group.status != "OPEN":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Group order is {group.status} and cannot accept new items.",
        )

    dish = db.get(Dish, payload.dish_id)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish not found.")

    rest = db.get(Restaurant, dish.restaurant_id)
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    if settings.enforce_open_hours and (not rest.is_open or not is_within_open_hours(rest.open_hours)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{rest.name} is currently closed.",
        )

    if group.restaurant_id is None:
        group.restaurant_id = rest.id
    elif group.restaurant_id != rest.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This group order is locked to restaurant {group.restaurant_id}.",
        )

    p_token = (payload.participant_token or "").strip() or secrets.token_hex(16)
    p_name = payload.participant_name.strip()

    item = GroupOrderItem(
        group_order_id=group.id,
        participant_name=p_name,
        participant_token=p_token,
        dish_id=dish.id,
        dish_name=dish.name,
        unit_price_paise=dish.price_paise,
        quantity=payload.quantity,
    )
    db.add(item)
    db.commit()
    db.refresh(group)

    is_host = bool(current_user and current_user.id == group.host_user_id)
    data = _serialize_group_order(db, group, is_host=is_host)
    data["participant_token"] = p_token
    data["added_item_id"] = item.id
    return data


@router.delete("/{share_code}/items/{item_id}")
def remove_group_order_item(
    share_code: str,
    item_id: int,
    x_participant_token: str | None = Header(default=None),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    group = _get_group_by_code(db, share_code)
    if group.status != "OPEN":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Group order is {group.status} and cannot be modified.",
        )
    item = db.get(GroupOrderItem, item_id)
    if not item or item.group_order_id != group.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group order item not found.")

    is_host = bool(current_user and current_user.id == group.host_user_id)
    is_owner = bool(x_participant_token and secrets.compare_digest(x_participant_token, item.participant_token))
    if not (is_host or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the host or the friend who added this item can remove it.",
        )

    db.delete(item)
    db.commit()
    db.refresh(group)
    return _serialize_group_order(db, group, is_host=is_host)


@router.post("/{share_code}/close")
def close_group_order(
    share_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    group = _get_group_by_code(db, share_code)
    if group.host_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the host can close this group order.")
    if group.status == "OPEN":
        group.status = "CLOSED"
        db.commit()
        db.refresh(group)
    return _serialize_group_order(db, group, is_host=True)


@router.post("/{share_code}/load-to-cart")
def load_group_order_to_host_cart(
    share_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    group = _get_group_by_code(db, share_code)
    if group.host_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the host can load this group order into their cart.",
        )
    if not group.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Group order has no items.")

    # Load into host's cart via standard cart_service so ALL host guardrails apply
    cart = get_or_create_cart(db, current_user)
    if cart.items:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Clear your existing cart before loading a group order.",
        )

    loaded = 0
    for it in group.items:
        add_item_to_cart(db, current_user, it.dish_id, it.quantity)
        loaded += 1

    group.status = "LOADED"
    db.commit()
    db.refresh(group)
    return {
        "group_order": _serialize_group_order(db, group, is_host=True),
        "loaded_entries": loaded,
        "next_step": "Open /chat to preview and explicitly confirm the combined order.",
    }
