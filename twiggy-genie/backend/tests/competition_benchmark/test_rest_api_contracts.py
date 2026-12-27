"""Section 4 — REST API Contract Testing (API001-API050)."""
from __future__ import annotations

import pytest

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestRestApiContracts:
    def test_API001_search_without_filters(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 120
        assert len(data["items"]) == 20

    def test_API002_search_by_city(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants?city=Bengaluru&limit=50")
        assert r.status_code == 200
        assert r.json()["total"] == 20
        assert all(i["city"] == "Bengaluru" for i in r.json()["items"])

    def test_API003_search_by_cuisine(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants?cuisine=South+Indian&limit=50")
        assert r.status_code == 200
        assert r.json()["total"] == 18

    def test_API004_search_by_restaurant_name_param(self, isolated_env):
        """REST /api/restaurants lacks a `query` param (MCP has it)."""
        r = isolated_env["client"].get("/api/restaurants?query=Chaat")
        # Expect filtering to narrow below 120 if supported
        assert r.status_code == 200
        assert r.json()["total"] < 120, "REST /api/restaurants silently ignores `query` parameter!"

    def test_API005_multiple_compatible_filters(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants?city=Bengaluru&is_open=true&veg_available=true&min_rating=3.0")
        assert r.status_code == 200
        assert all(i["city"] == "Bengaluru" and i["is_open"] for i in r.json()["items"])

    def test_API006_no_matching_results(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants?city=Atlantis")
        assert r.status_code == 200
        assert r.json()["total"] == 0 and r.json()["items"] == []

    def test_API007_API008_empty_and_whitespace_query(self, isolated_env):
        c = isolated_env["client"]
        assert c.get("/api/restaurants?city=").status_code == 200
        assert c.get("/api/restaurants?city=%20%20").status_code == 200

    def test_API009_API010_API011_filter_length_boundaries(self, isolated_env):
        c = isolated_env["client"]
        r100 = c.get(f"/api/restaurants?city={'a'*100}")
        r500 = c.get(f"/api/restaurants?city={'a'*500}")
        assert r100.status_code == 200
        assert r500.status_code in (200, 422)

    def test_API012_API013_result_limit_boundaries(self, isolated_env):
        c = isolated_env["client"]
        assert c.get("/api/restaurants?limit=1").status_code == 200
        assert len(c.get("/api/restaurants?limit=100").json()["items"]) == 100
        assert c.get("/api/restaurants?limit=0").status_code == 422
        assert c.get("/api/restaurants?limit=101").status_code == 422
        assert c.get("/api/restaurants?limit=-5").status_code == 422

    def test_API014_unicode_search(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants?city=बेंगलुरु")
        assert r.status_code == 200
        assert r.json()["total"] == 0

    def test_API015_sql_injection_payload(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants", params={"city": "' OR 1=1 --"})
        assert r.status_code == 200
        assert r.json()["total"] == 0

    def test_API016_oversized_search_payload(self, isolated_env):
        r = isolated_env["client"].get("/api/restaurants", params={"city": "x" * 10000})
        assert r.status_code in (200, 414, 422)

    def test_API017_API018_API019_coordinates_handling(self, isolated_env):
        c = isolated_env["client"]
        r_with = c.get("/api/restaurants/R001?user_lat=12.97&user_lng=77.59")
        r_no = c.get("/api/restaurants/R001")
        assert r_with.status_code == 200 and r_with.json()["delivery_estimate"]["estimation_method"] == "haversine_distance_estimate"
        assert r_no.status_code == 200 and r_no.json()["delivery_estimate"]["estimation_method"] == "deterministic_fallback_estimate"
        assert c.get("/api/restaurants/R001?user_lat=95&user_lng=77").status_code == 422
        assert c.get("/api/restaurants/R001?user_lat=12&user_lng=200").status_code == 422

    def test_API020_API021_API022_rest_mcp_parity(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru")
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        rest = c.get("/api/restaurants?city=Bengaluru&limit=5").json()["items"]
        is_err, mcp = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 5}))
        assert not is_err
        assert [r["id"] for r in rest] == [r["id"] for r in mcp["restaurants"]]
        for rr, mr in zip(rest, mcp["restaurants"]):
            assert rr["is_open"] == mr["is_open"]
            assert rr["delivery_estimate"]["estimated_delivery_minutes"] == mr["estimated_delivery_minutes"]

    def test_API023_to_API030_menu_contracts(self, isolated_env):
        c = isolated_env["client"]
        r = c.get("/api/restaurants/R001/menu")
        assert r.status_code == 200
        assert r.json()["total"] == 25
        assert all(d["price_paise"] >= 0 and isinstance(d["allergens"], list) for d in r.json()["items"])
        assert c.get("/api/restaurants/R9999/menu").status_code == 404
        assert c.get("/api/restaurants/bad-id/menu").status_code == 404
        # Read-only endpoint rejects POST/DELETE
        assert c.post("/api/restaurants/R001/menu", json={}).status_code == 405
        assert c.delete("/api/restaurants/R001/menu").status_code == 405

    def test_API031_to_API035_profile_contracts(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
        assert c.get("/api/auth/me", headers=_auth(tok)).status_code == 200
        r = c.patch("/api/auth/me", json={"city": "Mumbai", "diet": "jain", "budget": 600, "address": "1 Main", "lat": 19.07, "lng": 72.87}, headers=_auth(tok))
        assert r.status_code == 200
        assert r.json()["profile"]["city"] == "Mumbai"
        assert c.patch("/api/auth/me", json={"diet": "carnivore"}, headers=_auth(tok)).status_code == 422
        assert c.patch("/api/auth/me", json={"lat": 999}, headers=_auth(tok)).status_code == 422
        assert c.patch("/api/auth/me", json={"is_admin": True}, headers=_auth(tok)).status_code == 200

    def test_API036_clearing_nullable_profile_field(self, isolated_env):
        """Expect sending city=null to clear nullable city (currently ignored by `if payload.city is not None`)."""
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru", budget=500)
        r = c.patch("/api/auth/me", json={"city": None}, headers=_auth(tok))
        assert r.status_code == 200
        assert r.json()["profile"]["city"] is None, f"PATCH /api/auth/me cannot clear nullable city (got {r.json()['profile']['city']!r})"

    def test_API037_profile_persists_after_relogin(self, isolated_env):
        c = isolated_env["client"]
        tok1 = c.post("/api/auth/signup", json={"email": "relog@example.com", "password": "Password123!", "city": "Pune"}).json()["access_token"]
        c.patch("/api/auth/me", json={"city": "Hyderabad", "budget": 900}, headers=_auth(tok1))
        tok2 = c.post("/api/auth/login", json={"email": "relog@example.com", "password": "Password123!"}).json()["access_token"]
        prof = c.get("/api/auth/me", headers=_auth(tok2)).json()["profile"]
        assert prof["city"] == "Hyderabad" and prof["budget_paise"] == 90000

    def test_API038_to_API050_orders_contracts(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", city="Bengaluru", budget=5000)
        other = make_eval_token(c, diet="veg", city="Bengaluru", budget=5000)
        assert c.get("/api/orders", headers=_auth(tok)).json() == []
        assert c.get("/api/orders/9999/track", headers=_auth(tok)).status_code == 404
        assert c.post("/api/orders/9999/cancel", headers=_auth(tok)).status_code == 404

        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        prev = c.post("/api/orders/preview", headers=_auth(tok)).json()
        oid = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=_auth(tok)).json()["id"]

        assert len(c.get("/api/orders", headers=_auth(tok)).json()) == 1
        assert c.get(f"/api/orders/{oid}", headers=_auth(other)).status_code == 404
        assert c.get(f"/api/orders/{oid}/track", headers=_auth(tok)).status_code == 200
        assert c.get(f"/api/orders/{oid}/track", headers=_auth(other)).status_code == 404
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(other)).status_code == 404
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(tok)).status_code == 200
        # Repeated cancellation -> 409
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(tok)).status_code == 409
