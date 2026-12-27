"""Section 7 — MCP Tool Contracts & Native isError=True Tests (MCP024-MCP038, MCP050-MCP053)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models.commerce import OrderConfirmation

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


class TestMCPToolContracts:
    def test_MCP024_to_MCP031_all_eight_tools_happy_path(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", allergens=["peanut"], city="Bengaluru", budget=5000)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]

        err, sr = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "vegetarian_only": True, "limit": 5}))
        assert not err and sr["count"] > 0

        err, menu = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "get_menu", {"restaurant_id": "R001"}))
        assert not err and len(menu["dishes"]) == 25

        err, cart = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "add_to_cart", {"dish_id": "D0001", "quantity": 1}))
        assert not err and cart["subtotal_paise"] == 34300

        err, view = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "view_cart", {}))
        assert not err and len(view["items"]) == 1

        err, prev = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "preview_order", {}))
        assert not err and prev["total_paise"] == 38300
        conf = prev["confirmation_id"]

        err, placed = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "place_order", {"confirmation_id": conf}))
        assert not err and placed["status"] == "PLACED"
        oid = placed["order_id"]

        err, tracked = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "track_order", {"order_id": oid}))
        assert not err and tracked["status"] == "PLACED" and tracked["eta_is_simulated"] is True

        err, cancelled = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "cancel_order", {"order_id": oid, "reason": "bench"}))
        assert not err and cancelled["status"] == "CANCELLED"

    def test_MCP032_to_MCP038_native_is_error_true(self, isolated_env):
        c = isolated_env["client"]
        tok_veg = make_eval_token(c, diet="veg", allergens=["gluten", "tree_nut"], city="Bengaluru", budget=5000)
        tok_low = make_eval_token(c, diet="veg", allergens=[], city="Bengaluru", budget=350)
        sid_v = mcp_initialize(c, tok_veg).headers["mcp-session-id"]
        sid_l = mcp_initialize(c, tok_low).headers["mcp-session-id"]

        # MCP033: allergen violation -> native isError=True (D0003 has gluten, tree_nut)
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "add_to_cart", {"dish_id": "D0003", "quantity": 1}))
        assert err is True and "error" in body

        # MCP034: diet violation -> native isError=True (D0002 is nonveg)
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "add_to_cart", {"dish_id": "D0002", "quantity": 1}))
        assert err is True and "error" in body

        # MCP035: over-budget -> native isError=True (₹383 > ₹350)
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_low, sid_l, "add_to_cart", {"dish_id": "D0001", "quantity": 1}))
        assert err is True and "error" in body

        # MCP036: invalid confirmation -> native isError=True
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "place_order", {"confirmation_id": "bogus"}))
        assert err is True and "error" in body

        # MCP037: expired confirmation -> native isError=True
        mcp_call_raw(c, tok_veg, sid_v, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
        _, prev = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "preview_order", {}))
        conf = prev["confirmation_id"]
        with isolated_env["session_factory"]() as db:
            oc = db.scalar(select(OrderConfirmation).where(OrderConfirmation.confirmation_code == conf))
            oc.expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
            db.commit()
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "place_order", {"confirmation_id": conf}))
        assert err is True and "error" in body

        # MCP038: invalid order ID -> native isError=True
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "track_order", {"order_id": "not-a-number"}))
        assert err is True and "error" in body
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok_veg, sid_v, "track_order", {"order_id": "99999"}))
        assert err is True and "error" in body

    def test_MCP050_to_MCP053_mcp_rest_parity(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", city="Bengaluru", budget=383)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        rest_r = c.get("/api/restaurants?city=Bengaluru&limit=20").json()["items"]
        _, mcp_r = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 20}))
        rest_map = {r["id"]: r for r in rest_r}
        for mr in mcp_r["restaurants"]:
            rr = rest_map[mr["id"]]
            assert mr["is_open"] == rr["is_open"]
            assert mr["estimated_delivery_minutes"] == rr["delivery_estimate"]["estimated_delivery_minutes"]
            assert mr["prep_minutes"] == rr["delivery_estimate"]["prep_minutes"]
        # Budget exact ₹383 allowed on both
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        c.delete("/api/cart", headers={"Authorization": f"Bearer {tok}"})
        err, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "add_to_cart", {"dish_id": "D0001", "quantity": 1}))
        assert not err
