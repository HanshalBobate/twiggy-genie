"""Phase 23 regression tests: Critical security & reliability remediation."""
from __future__ import annotations

import json
import math
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import sessionmaker

import app.mcp.auth as mcp_auth_mod
import app.mcp.server as mcp_server_mod
from app.agent.safety import extract_constraints
from app.guardrails.validators import validate_allergens
from app.intelligence.understanding import understand_message
from app.models.restaurant import Dish, Restaurant
from app.services.delivery import validate_lat_lng


def _dish(allergens, name="Test Dish"):
    return SimpleNamespace(name=name, allergens=allergens)


# ---------------------------------------------------------------------------
# PRIORITY 0 — Allergen validation must fail closed
# ---------------------------------------------------------------------------

def test_p23_allergens_valid_empty_list():
    validate_allergens(["peanut"], _dish([]))


def test_p23_allergens_valid_list_with_peanut():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["peanut"], _dish(["peanut"]))
    assert exc.value.status_code == 422


def test_p23_allergens_json_scalar_string_fails_closed():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["peanut"], _dish('"peanut"'))
    assert exc.value.status_code == 422


def test_p23_allergens_malformed_json_fails_closed():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["peanut"], _dish("{not-valid-json"))
    assert exc.value.status_code == 422


def test_p23_allergens_null_metadata_fails_closed():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["peanut"], _dish(None))
    assert exc.value.status_code == 422


def test_p23_allergens_dict_object_fails_closed():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["peanut"], _dish({"peanut": True}))
    assert exc.value.status_code == 422


@pytest.mark.parametrize("bad_list", [["peanut", 123], ["peanut", None], ["peanut", ""], ["   "]])
def test_p23_allergens_mixed_invalid_entries_fail_closed(bad_list):
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["dairy"], _dish(bad_list))
    assert exc.value.status_code == 422


def test_p23_allergens_case_and_whitespace_normalization():
    with pytest.raises(HTTPException) as exc:
        validate_allergens(["  PEANUTS  "], _dish(["  Groundnut  "]))
    assert exc.value.status_code == 422


def test_p23_allergens_rest_blocks_peanut_user_on_malformed_dish(client, db_session):
    db_session.add_all(
        [
            Restaurant(id="R23", name="Safe Kitchen", city="Bengaluru", cuisine="Indian", rating=4.5, is_open=True, open_hours="00:00-23:59", price_band=2, lat=12.97, lng=77.59),
            Dish(id="D23_BAD", restaurant_id="R23", name="Broken Dish", veg_type="veg", jain_friendly=True, allergens='"peanut"', price_paise=15000, prep_minutes=10),
            Dish(id="D23_OK", restaurant_id="R23", name="Plain Rice", veg_type="veg", jain_friendly=True, allergens=[], price_paise=10000, prep_minutes=10),
            Dish(id="D23_PNT", restaurant_id="R23", name="Peanut Salad", veg_type="veg", jain_friendly=True, allergens=["peanut"], price_paise=12000, prep_minutes=10),
        ]
    )
    db_session.commit()
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D23_BAD", "quantity": 1}).status_code == 422
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D23_PNT", "quantity": 1}).status_code == 422
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D23_OK", "quantity": 1}).status_code == 200


# ---------------------------------------------------------------------------
# PRIORITY 1 — Contradictory diet preferences
# ---------------------------------------------------------------------------

def test_p23_contradictory_veg_and_nonveg():
    res = extract_constraints("I am vegetarian and non-veg, order me chicken.")
    assert "diet_conflict" in res
    assert set(res["diet_conflict"]) == {"veg", "nonveg"}
    assert "diet" not in res  # never silently pick looser nonveg


def test_p23_contradictory_short_veg_and_nonveg():
    res = extract_constraints("I am veg and non-veg")
    assert set(res["diet_conflict"]) == {"veg", "nonveg"}
    assert "diet" not in res


def test_p23_contradictory_jain_and_nonveg():
    res = extract_constraints("I eat Jain and non-veg food.")
    assert set(res["diet_conflict"]) == {"jain", "nonveg"}
    assert "diet" not in res


def test_p23_contradictory_eggetarian_and_veg():
    res = extract_constraints("I'm eggetarian and vegetarian.")
    assert set(res["diet_conflict"]) == {"eggetarian", "veg"}
    assert "diet" not in res


def test_p23_saved_veg_not_overwritten_by_contradiction():
    res = extract_constraints("I am vegetarian and non-veg, order me chicken.", {"diet": "veg"})
    assert res["diet"] == "veg"
    assert "diet_conflict" in res


def test_p23_clear_diets_and_explicit_conflict_resolution():
    assert extract_constraints("Strict vegetarian food please")["diet"] == "veg"
    assert extract_constraints("Order non-veg biryani")["diet"] == "nonveg"
    resolved = extract_constraints("Just vegetarian please.", {"diet": "veg", "diet_conflict": ["veg", "nonveg"]})
    assert resolved["diet"] == "veg"
    assert "diet_conflict" not in resolved


# ---------------------------------------------------------------------------
# PRIORITY 1 — Ambiguous request clarification
# ---------------------------------------------------------------------------

def test_p23_ambiguous_request_no_context_asks_clarification():
    u = understand_message("Get me something good.")
    assert u.clarification_needed is True
    assert u.clarification_question


def test_p23_ambiguous_request_with_saved_profile_no_unnecessary_question():
    u = understand_message(
        "Get me something good.",
        saved_profile={"diet": "veg", "city": "Nagpur", "budget_paise": 50000},
    )
    assert u.clarification_needed is False


def test_p23_clear_request_no_clarification():
    u = understand_message("Find vegetarian food under ₹500 in Nagpur.")
    assert u.clarification_needed is False
    assert u.city == "Nagpur"
    assert u.max_budget_paise == 50000


def test_p23_order_my_usual_no_clarification():
    u = understand_message("Order my usual.")
    assert u.references_history is True
    assert u.clarification_needed is False


def test_p23_vague_then_clear_clarification():
    first = understand_message("Get me something good.")
    assert first.clarification_needed is True
    second = understand_message("North Indian under ₹300", existing_session=first.session_context)
    assert second.clarification_needed is False
    assert second.cuisine == "North Indian"


def test_p23_diet_conflict_triggers_clarification():
    u = understand_message("I am vegetarian and non-veg, order me chicken.")
    assert u.clarification_needed is True
    assert "conflict" in (u.clarification_question or "").lower()


# ---------------------------------------------------------------------------
# PRIORITY 1 — Unicode obfuscation in allergen extraction
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "I am allergic to peanuts.",
        "I am allergic to p\u200beanuts",
        "no p\u200be\u200ca\u200dn\ufeffuts please",
        "ALLERGIC TO  PEANUTS!!",
        "मुझे p\u200beanuts से allergy है",
    ],
)
def test_p23_unicode_allergen_extraction(text):
    res = extract_constraints(text)
    assert "peanut" in res.get("allergens", [])


def test_p23_does_not_concatenate_unrelated_spaced_words():
    res = extract_constraints("I like pea nuts? No, wait, I want pea soup and nuts.")
    assert "peanut" not in res.get("allergens", [])


# ---------------------------------------------------------------------------
# PRIORITY 2 — Geolocation input validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lat,lng", [(-90.0, -180.0), (90.0, 180.0), (12.97, 77.59), (None, None)])
def test_p23_valid_coords_accepted(lat, lng):
    validate_lat_lng(lat, lng)


@pytest.mark.parametrize(
    "lat,lng",
    [(90.1, 0.0), (-90.1, 0.0), (0.0, 180.1), (0.0, -180.1), (math.nan, 0.0), (0.0, math.inf), (-math.inf, 0.0)],
)
def test_p23_invalid_coords_rejected_unit(lat, lng):
    with pytest.raises(ValueError):
        validate_lat_lng(lat, lng)


def test_p23_rest_endpoints_reject_invalid_coords(client, db_session):
    db_session.add(Restaurant(id="R_GEO", name="Geo Place", city="Bengaluru", cuisine="Indian", rating=4.2, is_open=True, open_hours="00:00-23:59", price_band=2, lat=12.97, lng=77.59))
    db_session.commit()
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}

    assert client.get("/api/restaurants?user_lat=90.1&user_lng=0").status_code == 422
    assert client.get("/api/restaurants?user_lat=-90.1&user_lng=0").status_code == 422
    assert client.get("/api/restaurants?user_lat=0&user_lng=180.1").status_code == 422
    assert client.get("/api/restaurants?user_lat=0&user_lng=-180.1").status_code == 422
    assert client.get("/api/restaurants?user_lat=nan&user_lng=0").status_code == 422
    assert client.get("/api/restaurants?user_lat=inf&user_lng=0").status_code == 422
    assert client.get("/api/restaurants/R_GEO?user_lat=999&user_lng=-999").status_code == 422
    assert client.get("/api/recommendations/restaurants?user_lat=999&user_lng=0", headers=h).status_code == 422
    assert client.post("/api/orders/preview", headers=h, json={"user_lat": 95.0, "user_lng": 77.0}).status_code == 422
    assert client.get("/api/restaurants/R_GEO?user_lat=12.97&user_lng=77.59").status_code == 200
    assert client.get("/api/restaurants/R_GEO").status_code == 200


# ---------------------------------------------------------------------------
# PRIORITY 1 — MCP search_restaurants query length & coord bounds (isError=True)
# ---------------------------------------------------------------------------

def test_p23_mcp_search_query_bounds_and_is_error(client, db_session, monkeypatch: pytest.MonkeyPatch):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_session.bind)
    monkeypatch.setattr(mcp_auth_mod, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(mcp_server_mod, "SessionLocal", TestingSessionLocal)

    db_session.add(Restaurant(id="R_MCP", name="Spice Hub", city="Bengaluru", cuisine="Indian", rating=4.5, is_open=True, open_hours="00:00-23:59", price_band=2, lat=12.97, lng=77.59))
    db_session.commit()

    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).json()["token"]
    mh = {"Authorization": f"Bearer {tok}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    init = client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "p23", "version": "1"}}})
    mh["Mcp-Session-Id"] = init.headers["mcp-session-id"]
    client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(args, rid):
        return client.post("/mcp", headers=mh, json={"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": "search_restaurants", "arguments": args}}).json()

    # Normal & empty queries succeed
    assert call({"query": "Spice"}, 2)["result"].get("isError") is not True
    assert call({"query": ""}, 3)["result"].get("isError") is not True
    # Exact max (120) succeeds
    assert call({"query": "A" * 120}, 4)["result"].get("isError") is not True
    # Max + 1 (121) -> isError=True
    assert call({"query": "A" * 121}, 5)["result"].get("isError") is True
    # 50,000 chars -> isError=True immediately
    assert call({"query": "A" * 50000}, 6)["result"].get("isError") is True
    # Invalid coordinates -> isError=True
    assert call({"user_lat": 999.0, "user_lng": 0.0}, 7)["result"].get("isError") is True
    # Subsequent normal search still succeeds
    ok_after = call({"query": "Spice"}, 8)
    assert ok_after["result"].get("isError") is not True
    assert "Spice Hub" in json.dumps(ok_after)
