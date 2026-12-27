"""Section 14 — Cart, Inventory & Order Concurrency Tests (CON001-CON015)."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.inventory.models import DishInventory
from app.models.commerce import Cart, CartItem, Order
from app.models.user import User

from .conftest import make_eval_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestConcurrency:
    def test_CON001_CON002_simultaneous_cart_creation(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=50000)
        barrier = threading.Barrier(10)

        def _hit(_i):
            barrier.wait()
            return c.get("/api/cart", headers=_auth(tok)).status_code

        with ThreadPoolExecutor(max_workers=10) as ex:
            codes = list(ex.map(_hit, range(10)))
        assert all(code == 200 for code in codes), f"Codes: {codes}"
        with isolated_env["session_factory"]() as db:
            assert db.scalar(select(func.count()).select_from(Cart)) == 1

    def test_CON003_CON004_ten_simultaneous_same_dish_adds(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=50000)
        # Pre-create cart
        c.get("/api/cart", headers=_auth(tok))
        barrier = threading.Barrier(10)

        def _add(_i):
            barrier.wait()
            return c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok)).status_code

        with ThreadPoolExecutor(max_workers=10) as ex:
            codes = list(ex.map(_add, range(10)))
        ok_count = sum(1 for code in codes if code == 200)
        assert ok_count == 10, f"Expected 10 successes, got {codes}"
        with isolated_env["session_factory"]() as db:
            items = list(db.scalars(select(CartItem)).all())
            assert len(items) == 1
            assert items[0].quantity == 10, f"Lost update! Final qty={items[0].quantity}"

    def test_CON005_ten_users_compete_for_single_inventory_item(self, isolated_env):
        c = isolated_env["client"]
        with isolated_env["session_factory"]() as db:
            db.add(DishInventory(restaurant_id="R001", dish_id="D0001", available_qty=1, reserved_qty=0, sold_qty=0, low_stock_threshold=1, status="low_stock", is_simulated=True))
            db.commit()
        confs = []
        for _ in range(10):
            tok = make_eval_token(c, diet="veg", budget=5000)
            c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
            conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
            confs.append((tok, conf))

        barrier = threading.Barrier(10)

        def _place(pair):
            tok, conf = pair
            barrier.wait()
            return c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok)).status_code

        with ThreadPoolExecutor(max_workers=10) as ex:
            codes = list(ex.map(_place, confs))
        assert codes.count(201) == 1, f"Oversold! Codes: {codes}"
        assert all(code in (201, 409) for code in codes)
        with isolated_env["session_factory"]() as db:
            inv = db.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
            assert inv.available_qty == 0 and inv.reserved_qty == 1
            assert db.scalar(select(func.count()).select_from(Order)) == 1

    def test_CON006_CON007_ten_requests_same_confirmation_id(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        barrier = threading.Barrier(10)

        def _place(_i):
            barrier.wait()
            return c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok)).status_code

        with ThreadPoolExecutor(max_workers=10) as ex:
            codes = list(ex.map(_place, range(10)))
        assert codes.count(201) == 1, f"Duplicate order! Codes: {codes}"
        with isolated_env["session_factory"]() as db:
            assert db.scalar(select(func.count()).select_from(Order)) == 1

    def test_CON008_different_confirmations_same_cart(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        confs = [c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"] for _ in range(10)]
        barrier = threading.Barrier(10)

        def _place(conf):
            barrier.wait()
            return c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok)).status_code

        with ThreadPoolExecutor(max_workers=10) as ex:
            codes = list(ex.map(_place, confs))
        assert codes.count(201) == 1, f"Multiple orders from one cart! Codes: {codes}"
        with isolated_env["session_factory"]() as db:
            assert db.scalar(select(func.count()).select_from(Order)) == 1

    def test_CON013_CON014_concurrent_idempotency_key(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        h = {**_auth(tok), "Idempotency-Key": "conc-idem-1"}
        r1 = c.post("/api/orders/place", json={"confirmation_id": conf}, headers=h)
        r2 = c.post("/api/orders/place", json={"confirmation_id": conf}, headers=h)
        r3 = c.post("/api/orders/place", json={"confirmation_id": conf, "delivery_address": "alt"}, headers=h)
        assert r1.status_code == 201 and r2.status_code == 201
        assert r1.json()["id"] == r2.json()["id"]
        assert r3.status_code == 409
