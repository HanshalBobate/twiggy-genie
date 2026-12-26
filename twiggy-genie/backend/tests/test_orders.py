from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order, OrderConfirmation
from app.models.restaurant import Dish, Restaurant
from app.services.order_simulator import advance_order_status, step_order_lifecycle


def _seed_order_data(db: Session) -> None:
    r1 = Restaurant(
        id="R001", name="Spice Garden", city="Bengaluru", cuisine="South Indian",
        rating=4.6, is_open=True, price_band=2, lat=12.97, lng=77.59,
    )
    d1 = Dish(
        id="D0001", restaurant_id="R001", name="Masala Dosa", veg_type="veg",
        jain_friendly=True, allergens=[], price_paise=12000, prep_minutes=12,
    )
    d2 = Dish(
        id="D0002", restaurant_id="R001", name="Feast Platter", veg_type="veg",
        jain_friendly=True, allergens=[], price_paise=210000, prep_minutes=25,
    )
    db.add_all([r1, d1, d2])
    db.commit()


def _headers(client: TestClient, budget: int = 5000) -> dict[str, str]:
    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": budget},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_order_preview_place_track_and_lifecycle(client: TestClient, db_session: Session) -> None:
    _seed_order_data(db_session)
    h1 = _headers(client)
    h2 = _headers(client)

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=h1)
    prev = client.post("/api/orders/preview", json={"user_lat": 12.95, "user_lng": 77.60}, headers=h1)
    assert prev.status_code == 200
    prev_data = prev.json()
    conf_id = prev_data["confirmation_id"]
    assert prev_data["subtotal_paise"] == 24000
    assert prev_data["delivery_fee_paise"] == 4000
    assert prev_data["total_paise"] == 28000

    # Place order
    place = client.post(
        "/api/orders/place",
        json={"confirmation_id": conf_id, "delivery_address": "MG Road, Bengaluru"},
        headers=h1,
    )
    assert place.status_code == 201
    order_id = place.json()["id"]
    assert place.json()["status"] == "PLACED"

    # Reused confirmation ID must fail
    reuse = client.post(
        "/api/orders/place",
        json={"confirmation_id": conf_id},
        headers=h1,
    )
    assert reuse.status_code == 409

    # Cross-user order access must fail
    assert client.get(f"/api/orders/{order_id}", headers=h2).status_code == 404
    assert client.get(f"/api/orders/{order_id}/track", headers=h2).status_code == 404

    # Simulator lifecycle transitions
    order = db_session.get(Order, order_id)
    assert order is not None
    step_order_lifecycle(db_session, order, note="Restaurant accepted")
    step_order_lifecycle(db_session, order, note="Preparing food")
    step_order_lifecycle(db_session, order, note="Ready for pickup")
    step_order_lifecycle(db_session, order, note="Out for delivery")
    step_order_lifecycle(db_session, order, note="Delivered")

    track = client.get(f"/api/orders/{order_id}/track", headers=h1)
    assert track.status_code == 200
    assert track.json()["order"]["status"] == "DELIVERED"
    assert len(track.json()["status_history"]) == 6

    # Cannot cancel after delivery
    cancel_after = client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Late"}, headers=h1)
    assert cancel_after.status_code == 400


def test_confirmation_expiry_and_modified_cart(client: TestClient, db_session: Session) -> None:
    _seed_order_data(db_session)
    h1 = _headers(client)

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h1)
    conf_id = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]

    # Modify cart after preview -> place must fail with 409
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h1)
    mod_resp = client.post("/api/orders/place", json={"confirmation_id": conf_id}, headers=h1)
    assert mod_resp.status_code == 409

    # Expired confirmation -> place must fail with 410
    conf_id_2 = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]
    conf_obj = db_session.scalar(select(OrderConfirmation).where(OrderConfirmation.confirmation_code == conf_id_2))
    assert conf_obj is not None
    conf_obj.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    exp_resp = client.post("/api/orders/place", json={"confirmation_id": conf_id_2}, headers=h1)
    assert exp_resp.status_code == 410


def test_order_cancellation_blocks_simulator(client: TestClient, db_session: Session) -> None:
    _seed_order_data(db_session)
    h1 = _headers(client)

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h1)
    conf_id = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]
    order_id = client.post("/api/orders/place", json={"confirmation_id": conf_id}, headers=h1).json()["id"]

    cancel_resp = client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Changed mind"}, headers=h1)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"

    order = db_session.get(Order, order_id)
    assert order is not None
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        advance_order_status(db_session, order, "ACCEPTED")
