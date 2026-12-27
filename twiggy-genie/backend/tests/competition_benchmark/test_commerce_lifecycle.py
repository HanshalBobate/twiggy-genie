"""Section 5 (Cart COM001-COM023) & Section 6 (Order Lifecycle LIFE001-LIFE025) Tests."""
from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.logistics.service import reject_order
from app.models.commerce import Order
from app.models.restaurant import Restaurant
from app.services.delivery import calculate_delivery_eta
from app.services.order_simulator import LIFECYCLE_SEQUENCE, step_order_lifecycle

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestCartCommerce:
    def test_COM001_to_COM004_add_and_reconcile(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        r1 = c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        assert r1.status_code == 200 and r1.json()["items"][0]["quantity"] == 1
        r2 = c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=_auth(tok))
        assert r2.status_code == 200 and r2.json()["items"][0]["quantity"] == 3
        assert len(r2.json()["items"]) == 1
        assert r2.json()["subtotal_paise"] == 34300 * 3

    def test_COM005_to_COM010_invalid_adds(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 0}, headers=_auth(tok)).status_code == 422
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": -2}, headers=_auth(tok)).status_code == 422
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 999999}, headers=_auth(tok)).status_code == 422
        assert c.post("/api/cart/items", json={"dish_id": "D99999", "quantity": 1}, headers=_auth(tok)).status_code == 404
        # Closed restaurant (pick first is_open=False)
        with isolated_env["session_factory"]() as db:
            closed = db.scalar(select(Restaurant).where(Restaurant.is_open.is_(False)))
            from app.models.restaurant import Dish
            cd = db.scalar(select(Dish).where(Dish.restaurant_id == closed.id, Dish.veg_type == "veg"))
        assert c.post("/api/cart/items", json={"dish_id": cd.id, "quantity": 1}, headers=_auth(tok)).status_code == 400

    def test_COM011_COM012_restaurant_mixing_rejected(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok)).status_code == 200
        # Find open restaurant != R001 with a veg dish
        with isolated_env["session_factory"]() as db:
            from app.models.restaurant import Dish
            other_rest = db.scalar(select(Restaurant).where(Restaurant.id != "R001", Restaurant.is_open.is_(True), Restaurant.open_hours == "10:00-23:00"))
            od = db.scalar(select(Dish).where(Dish.restaurant_id == other_rest.id, Dish.veg_type == "veg"))
        r = c.post("/api/cart/items", json={"dish_id": od.id, "quantity": 1}, headers=_auth(tok))
        assert r.status_code == 409

    def test_COM013_to_COM018_totals_and_delivery_fee(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        assert c.get("/api/cart", headers=_auth(tok)).json()["items"] == []
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        cart = c.get("/api/cart", headers=_auth(tok)).json()
        assert cart["subtotal_paise"] == 34300
        assert cart["items"][0]["line_total_paise"] == 34300
        prev = c.post("/api/orders/preview", headers=_auth(tok)).json()
        assert prev["subtotal_paise"] == 34300
        assert prev["delivery_fee_paise"] == 4000
        assert prev["total_paise"] == 38300

    def test_COM021_COM023_cart_isolation_and_relogin_persistence(self, isolated_env):
        c = isolated_env["client"]
        tok1 = c.post("/api/auth/signup", json={"email": "cpersist@example.com", "password": "Password123!"}).json()["access_token"]
        tok_b = make_eval_token(c)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok1))
        assert c.get("/api/cart", headers=_auth(tok_b)).json()["items"] == []
        tok2 = c.post("/api/auth/login", json={"email": "cpersist@example.com", "password": "Password123!"}).json()["access_token"]
        assert c.get("/api/cart", headers=_auth(tok2)).json()["subtotal_paise"] == 34300


class TestOrderLifecycle:
    def _create_order(self, client, token) -> int:
        client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(token))
        prev = client.post("/api/orders/preview", headers=_auth(token)).json()
        return client.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=_auth(token)).json()["id"]

    def test_LIFE001_to_LIFE006_full_lifecycle(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        oid = self._create_order(c, tok)
        with isolated_env["session_factory"]() as db:
            order = db.get(Order, oid)
            assert order.status == "PLACED"
            seen = [order.status]
            while order.status != "DELIVERED":
                order = step_order_lifecycle(db, order)
                seen.append(order.status)
            assert seen == list(LIFECYCLE_SEQUENCE)

    def test_LIFE007_LIFE008_LIFE009_terminal_immutable(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        oid = self._create_order(c, tok)
        with isolated_env["session_factory"]() as db:
            order = db.get(Order, oid)
            while order.status != "DELIVERED":
                order = step_order_lifecycle(db, order)
            with pytest.raises(HTTPException) as exc:
                step_order_lifecycle(db, order)
            assert exc.value.status_code == 400
        # LIFE013: cannot cancel after delivery
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(tok)).status_code == 400

    def test_LIFE010_LIFE011_LIFE012_cancel_policies(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        # Cancel after PREPARING -> allowed
        o1 = self._create_order(c, tok)
        with isolated_env["session_factory"]() as db:
            ord1 = db.get(Order, o1)
            step_order_lifecycle(db, ord1)  # ACCEPTED
            step_order_lifecycle(db, ord1)  # PREPARING
        assert c.post(f"/api/orders/{o1}/cancel", headers=_auth(tok)).status_code == 200
        # Cancel after dispatch (OUT_FOR_DELIVERY) -> blocked
        o2 = self._create_order(c, tok)
        with isolated_env["session_factory"]() as db:
            ord2 = db.get(Order, o2)
            for _ in range(4):
                ord2 = step_order_lifecycle(db, ord2)
            assert ord2.status == "OUT_FOR_DELIVERY"
        assert c.post(f"/api/orders/{o2}/cancel", headers=_auth(tok)).status_code == 400

    def test_LIFE015_rejected_order(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        oid = self._create_order(c, tok)
        with isolated_env["session_factory"]() as db:
            order = db.get(Order, oid)
            updated = reject_order(db, order, "Simulated kitchen full")
            assert updated.status == "REJECTED"
            with pytest.raises(HTTPException):
                reject_order(db, updated, "Second reject")

    def test_LIFE017_to_LIFE025_eta_consistency_and_simulated_label(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        prev = c.post("/api/orders/preview", headers=_auth(tok)).json()
        eta_direct = calculate_delivery_eta(10, None, None)
        assert prev["estimated_delivery_minutes"] == eta_direct.estimated_delivery_minutes
        assert prev["estimated_delivery_minutes"] >= 10
        assert eta_direct.is_estimate is True
        oid = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=_auth(tok)).json()["id"]
        is_err, trk = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "track_order", {"order_id": str(oid)}))
        assert not is_err
        assert trk["eta_is_simulated"] is True
        assert trk["estimated_delivery_minutes"] == prev["estimated_delivery_minutes"]
