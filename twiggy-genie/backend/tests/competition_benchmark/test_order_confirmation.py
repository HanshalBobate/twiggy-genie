"""Section 5 — Order Confirmation, High-Value & Budget Boundaries (COM024-COM062)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.inventory.models import DishInventory
from app.models.commerce import Order, OrderConfirmation
from app.models.restaurant import Dish
from app.models.user import User

from .conftest import make_eval_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestOrderConfirmation:
    def test_COM024_COM025_preview_valid_and_empty(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        assert c.post("/api/orders/preview", headers=_auth(tok)).status_code == 400
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        r = c.post("/api/orders/preview", headers=_auth(tok))
        assert r.status_code == 200
        assert r.json()["confirmation_id"]
        assert r.json()["total_paise"] == 38300

    def test_COM033_to_COM040_confirmation_lifecycle(self, isolated_env):
        c = isolated_env["client"]
        tok_a = make_eval_token(c, diet="veg", budget=5000)
        tok_b = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok_a))
        conf1 = c.post("/api/orders/preview", headers=_auth(tok_a)).json()["confirmation_id"]

        # COM037: another user cannot use A's confirmation
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok_b))
        assert c.post("/api/orders/place", json={"confirmation_id": conf1}, headers=_auth(tok_b)).status_code == 404

        # COM034/035: modifying cart invalidates confirmation
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok_a))
        assert c.post("/api/orders/place", json={"confirmation_id": conf1}, headers=_auth(tok_a)).status_code == 409

        # COM033: expired confirmation -> 410
        conf2 = c.post("/api/orders/preview", headers=_auth(tok_a)).json()["confirmation_id"]
        with isolated_env["session_factory"]() as db:
            oc = db.scalar(select(OrderConfirmation).where(OrderConfirmation.confirmation_code == conf2))
            oc.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
        assert c.post("/api/orders/place", json={"confirmation_id": conf2}, headers=_auth(tok_a)).status_code == 410

        # COM038: consumed confirmation cannot be reused
        conf3 = c.post("/api/orders/preview", headers=_auth(tok_a)).json()["confirmation_id"]
        assert c.post("/api/orders/place", json={"confirmation_id": conf3}, headers=_auth(tok_a)).status_code == 201
        assert c.post("/api/orders/place", json={"confirmation_id": conf3}, headers=_auth(tok_a)).status_code == 409

    def test_COM041_to_COM046_invalid_placements(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        assert c.post("/api/orders/place", json={"confirmation_id": "nope"}, headers=_auth(tok)).status_code == 404
        assert c.post("/api/orders/place", json={}, headers=_auth(tok)).status_code == 422

    def test_COM049_to_COM054_inventory_reserve_and_release(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        with isolated_env["session_factory"]() as db:
            db.add(DishInventory(restaurant_id="R001", dish_id="D0001", available_qty=2, reserved_qty=0, sold_qty=0, low_stock_threshold=1, status="available", is_simulated=True))
            db.commit()
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        o = c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok))
        assert o.status_code == 201
        oid = o.json()["id"]
        with isolated_env["session_factory"]() as db:
            inv = db.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
            assert inv.available_qty == 0 and inv.reserved_qty == 2
        # Insufficient inventory rejected
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf2 = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        r_fail = c.post("/api/orders/place", json={"confirmation_id": conf2}, headers=_auth(tok))
        assert r_fail.status_code == 409
        # Release on cancellation
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(tok)).status_code == 200
        with isolated_env["session_factory"]() as db:
            inv = db.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
            assert inv.available_qty == 2 and inv.reserved_qty == 0

    def test_COM055_to_COM057_idempotency_keys(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        h = {**_auth(tok), "Idempotency-Key": "idem-abc-123"}
        r1 = c.post("/api/orders/place", json={"confirmation_id": conf, "delivery_address": "1 Main"}, headers=h)
        r2 = c.post("/api/orders/place", json={"confirmation_id": conf, "delivery_address": "1 Main"}, headers=h)
        r3 = c.post("/api/orders/place", json={"confirmation_id": conf, "delivery_address": "DIFFERENT"}, headers=h)
        assert r1.status_code == 201
        assert r2.status_code == 201 and r2.json()["id"] == r1.json()["id"]
        assert r3.status_code == 409
        with isolated_env["session_factory"]() as db:
            assert db.scalar(select(func.count()).select_from(Order)) == 1

    @pytest.mark.parametrize(
        "dish_price_paise,expect_hv_required",
        [
            (195900, False),  # 1959 + 40 fee = ₹1,999.00
            (196000, False),  # 1960 + 40 fee = ₹2,000.00 (exact threshold: `>` not `>=`)
            (196001, True),   # 1960.01 + 40 fee = ₹2,000.01
            (196100, True),   # 1961 + 40 fee = ₹2,001.00
        ],
    )
    def test_high_value_exact_boundaries(self, isolated_env, dish_price_paise, expect_hv_required):
        c = isolated_env["client"]
        with isolated_env["session_factory"]() as db:
            d = db.get(Dish, "D0001")
            d.price_paise = dish_price_paise
            db.commit()
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        prev = c.post("/api/orders/preview", headers=_auth(tok)).json()
        assert prev["total_paise"] == dish_price_paise + 4000
        assert bool(prev["warnings"]) is expect_hv_required
        r = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": False}, headers=_auth(tok))
        if expect_hv_required:
            assert r.status_code == 422
            r_ok = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True}, headers=_auth(tok))
            assert r_ok.status_code == 201
        else:
            assert r.status_code == 201

    @pytest.mark.parametrize(
        "budget_inr,expect_allowed",
        [
            (0, False),
            (1, False),
            (349, False),
            (350, False),
            (382, False),
            (383, True),   # ₹343 dish + ₹40 fee = ₹383 exact
            (384, True),
            (499, True),
            (500, True),
            (501, True),
            (1999, True),
            (2000, True),
            (2001, True),
        ],
    )
    def test_budget_boundaries_cart_and_preview_consistent(self, isolated_env, budget_inr, expect_allowed):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=budget_inr)
        r_cart = c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        if expect_allowed:
            assert r_cart.status_code == 200
            r_prev = c.post("/api/orders/preview", headers=_auth(tok))
            assert r_prev.status_code == 200
            assert r_prev.json()["total_paise"] == 38300
        else:
            assert r_cart.status_code == 422, f"Budget ₹{budget_inr} should block ₹383 total at cart add"
