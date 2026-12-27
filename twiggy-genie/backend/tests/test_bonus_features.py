"""Tests for bonus features: Hinglish, Time/Weather contextual suggestions, and Group Orders."""
from __future__ import annotations

from datetime import datetime, timezone

from app.agent.safety import (
    extract_constraints,
    is_explicit_confirmation,
    parse_target_quantity,
)
from app.main import app
from app.recommendations.contextual import _describe_weather_code, resolve_meal_slot


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _signup_user(client: TestClient, email: str, diet: str = "veg", allergens=None, budget: int = 1000) -> str:
    r = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Bonus Tester",
            "email": email,
            "password": "TestPassword123!",
            "diet": diet,
            "city": "Bengaluru",
            "allergens": allergens or [],
            "budget": budget,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


def _seed_restaurant_and_dish(db):
    from app.models.restaurant import Dish, Restaurant

    rest = db.get(Restaurant, "R_BONUS_1")
    if rest is None:
        rest = Restaurant(
            id="R_BONUS_1",
            name="Bonus Spice Kitchen",
            city="Bengaluru",
            cuisine="South Indian",
            rating=4.5,
            price_band=2,
            open_hours="00:00-23:59",
            is_open=True,
            lat=12.97,
            lng=77.59,
            description="Clean test kitchen",
        )
        db.add(rest)
        db.flush()
    dish = db.get(Dish, "D_BONUS_1")
    if dish is None:
        dish = Dish(
            id="D_BONUS_1",
            restaurant_id="R_BONUS_1",
            name="Crispy Masala Dosa",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=[],
            price_paise=18000,
            prep_minutes=15,
        )
        db.add(dish)
    db.commit()
    return {"id": "R_BONUS_1"}, [{"id": "D_BONUS_1", "veg_type": "veg", "allergens": []}]


def test_hinglish_constraints_quantity_and_confirmation():
    c = extract_constraints("kuch teekha veg dikhao 300 ke andar, moongfali nahi")
    assert c["diet"] == "veg"
    assert "peanut" in c["allergens"]
    assert c["max_budget"] == 300
    assert c["spice_preference"] == "spicy"

    c2 = extract_constraints("500 tak kam mirch bina dairy")
    assert c2["max_budget"] == 500
    assert c2["spice_preference"] == "mild"
    assert "dairy" in c2["allergens"]

    assert parse_target_quantity("do kar do") == 2
    assert parse_target_quantity("teen kar do") == 3
    assert parse_target_quantity("ek aur") is None

    assert is_explicit_confirmation("haan ji") is True
    assert is_explicit_confirmation("order kar do") is True
    assert is_explicit_confirmation("abhi nahi") is False
    assert is_explicit_confirmation("mat karo") is False


def test_meal_slots_ist_and_weather_mapping():
    # IST = UTC + 5:30
    assert resolve_meal_slot(datetime(2026, 12, 27, 3, 0, tzinfo=timezone.utc))["slot"] == "breakfast"  # 08:30 IST
    assert resolve_meal_slot(datetime(2026, 12, 27, 7, 30, tzinfo=timezone.utc))["slot"] == "lunch"      # 13:00 IST
    assert resolve_meal_slot(datetime(2026, 12, 27, 11, 30, tzinfo=timezone.utc))["slot"] == "snacks"    # 17:00 IST
    assert resolve_meal_slot(datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc))["slot"] == "dinner"     # 20:30 IST
    assert resolve_meal_slot(datetime(2026, 12, 27, 18, 30, tzinfo=timezone.utc))["slot"] == "late_night" # 00:00 IST

    assert _describe_weather_code(61, 24.0)[0] == "rainy"
    assert _describe_weather_code(0, 35.0)[0] == "hot"
    assert _describe_weather_code(0, 16.0)[0] == "cool"
    assert _describe_weather_code(0, 26.0)[0] == "pleasant"


def test_contextual_recommendations_endpoint_enforces_guardrails(client, monkeypatch):
    monkeypatch.setattr(
        "app.recommendations.contextual.fetch_weather_for_location",
        lambda *_args, **_kwargs: {
            "available": True,
            "source": "mocked-test",
            "condition": "rainy",
            "temperature_c": 22.0,
            "mood_note": "Rainy test mood",
            "keywords": ["chaat", "masala"],
        },
    )
    tok = _signup_user(client, "ctx-bonus@example.com", diet="veg", allergens=["peanut"], budget=500)
    r = client.get("/api/recommendations/contextual?city=Bengaluru&limit=5", headers=_auth_header(tok))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["weather"]["condition"] == "rainy"
    assert data["meal_slot"] in {"breakfast", "lunch", "snacks", "dinner", "late_night"}
    for item in data["suggestions"]:
        assert item["veg_type"] == "veg"
        assert item["price_paise"] + 4000 <= 50000


def test_group_order_shared_link_full_lifecycle(client, db_session, monkeypatch):
    monkeypatch.setattr("app.config.settings.enforce_open_hours", False)
    host_tok = _signup_user(client, "group-host@example.com", diet="veg", allergens=["peanut"], budget=2000)
    other_tok = _signup_user(client, "group-other@example.com", diet="veg", allergens=[], budget=1000)
    rest, dishes = _seed_restaurant_and_dish(db_session)
    safe_dish = next(
        (d for d in dishes if d.get("veg_type") == "veg" and "peanut" not in (d.get("allergens") or [])),
        None,
    )
    assert safe_dish is not None

    # 1. Host creates shareable room (restaurant auto-locks on first friend item)
    cr = client.post(
        "/api/group-orders",
        json={"title": "Team Lunch", "note": "Add before 1 PM"},
        headers=_auth_header(host_tok),
    )
    assert cr.status_code == 201, cr.text
    code = cr.json()["share_code"]
    assert cr.json()["status"] == "OPEN"

    # 2. Unauthenticated friend reads room (no host email exposed!)
    gr = client.get(f"/api/group-orders/{code}")
    assert gr.status_code == 200
    assert "group-host@example.com" not in gr.text

    # 3. Friend adds item without logging in
    ar = client.post(
        f"/api/group-orders/{code}/items",
        json={"participant_name": "Rohan", "dish_id": safe_dish["id"], "quantity": 1},
    )
    assert ar.status_code == 201, ar.text
    ar_data = ar.json()
    assert ar_data["restaurant_id"] == rest["id"]
    friend_token = ar_data["participant_token"]
    item_id = ar_data["added_item_id"]

    # 4. Wrong user cannot delete item; friend token can delete
    bad_del = client.delete(
        f"/api/group-orders/{code}/items/{item_id}",
        headers=_auth_header(other_tok),
    )
    assert bad_del.status_code == 403

    # 5. Add a second item so we can test load-to-cart after deleting first
    ar2 = client.post(
        f"/api/group-orders/{code}/items",
        json={
            "participant_name": "Rohan",
            "dish_id": safe_dish["id"],
            "quantity": 1,
            "participant_token": friend_token,
        },
    )
    assert ar2.status_code == 201

    ok_del = client.delete(
        f"/api/group-orders/{code}/items/{item_id}",
        headers={"x-participant-token": friend_token},
    )
    assert ok_del.status_code == 200

    # 6. Host closes room; new additions rejected with 409
    cl = client.post(f"/api/group-orders/{code}/close", headers=_auth_header(host_tok))
    assert cl.status_code == 200
    assert cl.json()["status"] == "CLOSED"

    rej = client.post(
        f"/api/group-orders/{code}/items",
        json={"participant_name": "Late Friend", "dish_id": safe_dish["id"], "quantity": 1},
    )
    assert rej.status_code == 409

    # 7. Host loads group items into their real cart via standard guardrail-checked cart service
    ld = client.post(f"/api/group-orders/{code}/load-to-cart", headers=_auth_header(host_tok))
    assert ld.status_code == 200, ld.text
    assert ld.json()["group_order"]["status"] == "LOADED"
    cart = client.get("/api/cart", headers=_auth_header(host_tok)).json()
    assert len(cart["items"]) == 1
