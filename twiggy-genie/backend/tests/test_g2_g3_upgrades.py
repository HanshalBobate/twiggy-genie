"""Tests for G2 past-order memory prompt injection, G3 SSE order stream, and demo simulate-step."""
from __future__ import annotations

import json

from app.agent.prompts import build_system_prompt
from app.models.commerce import Order, OrderItem, OrderStatusHistory
from app.models.restaurant import Dish, Restaurant


def _auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def _signup(client, email: str) -> tuple[str, int]:
    r = client.post(
        "/api/auth/signup",
        json={
            "full_name": "G2G3 Tester",
            "email": email,
            "password": "TestPassword123!",
            "diet": "veg",
            "city": "Bengaluru",
            "allergens": [],
            "budget": 800,
        },
    )
    assert r.status_code == 201, r.text
    tok = r.json()["access_token"]
    me = client.get("/api/auth/me", headers=_auth(tok)).json()
    return tok, me["id"]


def _seed_order(db_session, user_id: int, status: str = "PLACED") -> Order:
    rest = db_session.get(Restaurant, "R_G3_1")
    if rest is None:
        rest = Restaurant(
            id="R_G3_1",
            name="Dosa Lab",
            city="Bengaluru",
            cuisine="South Indian",
            rating=4.6,
            price_band=2,
            open_hours="00:00-23:59",
            is_open=True,
            lat=12.97,
            lng=77.59,
            description="Test",
        )
        db_session.add(rest)
        db_session.flush()
    dish = db_session.get(Dish, "D_G3_1")
    if dish is None:
        dish = Dish(
            id="D_G3_1",
            restaurant_id="R_G3_1",
            name="Ghee Roast Dosa",
            veg_type="veg",
            jain_friendly=False,
            spice_level=2,
            allergens=["dairy"],
            price_paise=20000,
            prep_minutes=15,
        )
        db_session.add(dish)
        db_session.flush()
    order = Order(
        user_id=user_id,
        restaurant_id="R_G3_1",
        status=status,
        subtotal_paise=20000,
        delivery_fee_paise=4000,
        total_paise=24000,
        estimated_delivery_minutes=25,
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            order_id=order.id,
            dish_id="D_G3_1",
            dish_name="Ghee Roast Dosa",
            unit_price_paise=20000,
            quantity=1,
        )
    )
    db_session.add(OrderStatusHistory(order_id=order.id, status=status, note="Placed"))
    db_session.commit()
    db_session.refresh(order)
    return order


def test_g2_system_prompt_injects_past_order_memory_honestly():
    empty_prompt = build_system_prompt({}, None, past_order_memory={"evidence_order_count": 0})
    assert "do NOT claim to remember" in empty_prompt

    rich_prompt = build_system_prompt(
        {},
        None,
        past_order_memory={
            "evidence_order_count": 3,
            "favorite_restaurants": [{"restaurant_id": "R001", "count": 3}],
            "frequently_ordered_dishes": [{"dish_name": "Ghee Roast Dosa", "quantity": 4}],
        },
    )
    assert "Ghee Roast Dosa" in rich_prompt
    assert "R001" in rich_prompt
    assert "Past order memory (verified DB history" in rich_prompt


def test_g3_simulate_step_and_owner_isolation(client, db_session):
    owner_tok, owner_id = _signup(client, "g3-owner@example.com")
    other_tok, _ = _signup(client, "g3-other@example.com")
    order = _seed_order(db_session, owner_id, status="PLACED")

    # Non-owner blocked
    bad = client.post(f"/api/orders/{order.id}/simulate-step", headers=_auth(other_tok))
    assert bad.status_code in (403, 404)

    # Owner advances PLACED -> ACCEPTED -> PREPARING
    r1 = client.post(f"/api/orders/{order.id}/simulate-step", headers=_auth(owner_tok))
    assert r1.status_code == 200, r1.text
    assert r1.json()["order"]["status"] == "ACCEPTED"

    r2 = client.post(f"/api/orders/{order.id}/simulate-step", headers=_auth(owner_tok))
    assert r2.status_code == 200, r2.text
    assert r2.json()["order"]["status"] == "PREPARING"


def test_g3_order_sse_stream_pushes_event_and_enforces_auth(client, db_session):
    owner_tok, owner_id = _signup(client, "g3-sse-owner@example.com")
    other_tok, _ = _signup(client, "g3-sse-other@example.com")
    order = _seed_order(db_session, owner_id, status="DELIVERED")

    # Missing/wrong auth rejected
    assert client.get(f"/api/orders/{order.id}/stream").status_code == 401
    assert client.get(f"/api/orders/{order.id}/stream", headers=_auth(other_tok)).status_code in (403, 404)

    # Owner receives valid SSE order_status frame and closes cleanly on terminal DELIVERED
    r = client.get(f"/api/orders/{order.id}/stream?max_events=2", headers=_auth(owner_tok))
    assert r.status_code == 200
    assert "text/event-stream" in r.headers.get("content-type", "")
    assert "event: order_status" in r.text
    data_line = next(line for line in r.text.splitlines() if line.startswith("data: "))
    payload = json.loads(data_line[6:])
    assert payload["order"]["id"] == order.id
    assert payload["order"]["status"] == "DELIVERED"
    assert payload["is_simulated"] is True
