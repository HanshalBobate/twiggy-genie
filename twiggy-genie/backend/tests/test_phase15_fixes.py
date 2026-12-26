"""Phase 15 regression tests covering P0.1-P0.4 and P1.1-P1.5."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import sessionmaker

import app.mcp.auth as mcp_auth_mod
import app.mcp.server as mcp_server_mod
from app.agent.orchestrator import _check_place_order_authorization, _compact_tool_result_for_llm, _estimate_cost_usd
from app.agent.prompts import build_system_prompt
from app.agent.safety import is_explicit_confirmation, parse_target_quantity
from app.config import settings
from app.models.restaurant import Dish, Restaurant
from app.services.delivery import calculate_delivery_eta, is_within_open_hours


def test_p0_2_confirmation_classifier_matrix():
    for msg in ["Yes", "Yes.", "Yes please", "Yes, place it", "Go ahead", "Confirm order", "confirm"]:
        assert is_explicit_confirmation(msg) is True, f"Expected confirm for {msg!r}"
        allowed, hv, _ = _check_place_order_authorization(msg, 50000, "conf-123")
        assert allowed is True and hv is False
    # No confirmation allowed when no pending preview exists
    allowed_no_prev, _, _ = _check_place_order_authorization("Yes", 50000, None)
    assert allowed_no_prev is False

    for msg in [
        "No",
        "Not yet",
        "Change the drink",
        "Looks interesting",
        "Maybe",
        "Yes, but remove the dessert",
        "Looks good?",
    ]:
        assert is_explicit_confirmation(msg) is False, f"Expected reject/ambiguous for {msg!r}"
        allowed, _, _ = _check_place_order_authorization(msg, 50000, "conf-123")
        assert allowed is False

    # High-value > ₹2,000 still blocks bare "Yes"
    allowed_hv, _, reason = _check_place_order_authorization("Yes", 250000, "conf-123")
    assert allowed_hv is False and "High-value" in (reason or "")


def test_p0_1_target_quantity_parsing():
    assert parse_target_quantity("Make it two.") == 2
    assert parse_target_quantity("Actually, make it 3") == 3
    assert parse_target_quantity("set quantity to 4") == 4
    assert parse_target_quantity("Add two") is None
    assert parse_target_quantity("Add another one") is None


def test_p0_3_and_p0_4_prompt_profile_cart_and_compaction():
    p = build_system_prompt(
        constraints={"diet": "veg"},
        pending_confirmation_id=None,
        profile_context={"city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget_inr": 300.0},
        cart_items=[{"dish_id": "D0001", "dish_name": "Dosa", "quantity": 1}],
    )
    assert "Bengaluru" in p
    assert "peanut" in p
    assert "D0001" in p
    assert "delta=1" in p

    huge_menu = {
        "restaurant": {"id": "R001", "name": "Test", "city": "Bengaluru", "is_open": True},
        "dishes": [
            {"id": f"D{i}", "name": f"Dish {i}", "veg_type": "veg" if i % 2 == 0 else "nonveg", "jain_friendly": False, "spice_level": 2, "allergens": [], "price_paise": 20000, "prep_minutes": 15}
            for i in range(25)
        ],
    }
    compact = _compact_tool_result_for_llm("get_menu", huge_menu, {"diet": "veg", "allergens": []})
    assert len(compact["dishes"]) == 10
    assert compact["dishes"][0]["veg"] == "veg"
    assert _estimate_cost_usd(1000, 500) is None


def test_p1_3_open_hours_ist_and_overnight():
    # 06:00 UTC = 11:30 IST (inside 10:00-23:00)
    assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)) is True
    # 19:00 UTC = 00:30 IST (outside 10:00-23:00, INSIDE overnight 18:00-02:00)
    assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 19, 0, tzinfo=timezone.utc)) is False
    assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 19, 0, tzinfo=timezone.utc)) is True
    # 21:00 UTC = 02:30 IST (outside 18:00-02:00)
    assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)) is False


def test_p1_1_p1_2_p1_4_p1_5_commerce_contracts(client, db_session, monkeypatch: pytest.MonkeyPatch):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_session.bind)
    monkeypatch.setattr(mcp_auth_mod, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(mcp_server_mod, "SessionLocal", TestingSessionLocal)

    db_session.add_all(
        [
            Restaurant(id="R001", name="Test Kitchen", city="Bengaluru", cuisine="South Indian", rating=4.5, is_open=True, open_hours="10:00-23:00", price_band=2, lat=12.97, lng=77.59),
            Dish(id="D0001", restaurant_id="R001", name="Masala Dosa", veg_type="veg", jain_friendly=False, allergens=[], price_paise=34300, prep_minutes=20, rating=4.5),
            Dish(id="D0002", restaurant_id="R001", name="Chicken Curry", veg_type="nonveg", jain_friendly=False, allergens=[], price_paise=20000, prep_minutes=20, rating=4.4),
        ]
    )
    db_session.commit()

    # P1.1: PATCH /api/auth/me updates address, coords, city, diet, budget
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Delhi", "budget": 350}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    upd = client.patch(
        "/api/auth/me",
        headers=h,
        json={"city": "Bengaluru", "address": "MG Road", "lat": 12.97, "lng": 77.59},
    )
    assert upd.status_code == 200
    assert upd.json()["profile"]["address"] == "MG Road"
    assert upd.json()["profile"]["lat"] == 12.97

    # P1.2: GET /api/restaurants/{id} includes delivery_estimate using real prep_minutes=20
    one = client.get("/api/restaurants/R001", params={"user_lat": 12.97, "user_lng": 77.59}).json()
    assert one["delivery_estimate"] is not None
    assert one["delivery_estimate"]["prep_minutes"] == 20
    far = client.get("/api/restaurants/R001", params={"user_lat": 13.20, "user_lng": 77.80}).json()
    assert far["delivery_estimate"]["estimated_delivery_minutes"] > one["delivery_estimate"]["estimated_delivery_minutes"]

    # P1.5: Budget ₹350 rejects D0001 (₹343 + ₹40 fee = ₹383 > ₹350) right at add_to_cart!
    r_bud = client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1})
    assert r_bud.status_code == 422

    # Exact budget ₹383 succeeds!
    client.patch("/api/auth/me", headers=h, json={"budget": 383})
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200

    # P1.4: MCP business error returns isError=True AND {"error": ...} JSON
    mh = {"Authorization": f"Bearer {tok}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    init = client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}})
    sid = init.headers["mcp-session-id"]
    mh["Mcp-Session-Id"] = sid
    client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    bad = client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "add_to_cart", "arguments": {"dish_id": "D0002", "quantity": 1}}}).json()
    assert bad["result"]["isError"] is True
    assert "error" in json.loads(bad["result"]["content"][0]["text"])

    # Also verify MCP search_restaurants returns real prep_minutes=20 & uses profile coords!
    sr = client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "limit": 5}}}).json()
    r0 = json.loads(sr["result"]["content"][0]["text"])["restaurants"][0]
    assert r0["prep_minutes"] == 20
    assert r0["distance_km"] == 0.0
    assert r0["eta_method"] == "haversine_distance_estimate"
