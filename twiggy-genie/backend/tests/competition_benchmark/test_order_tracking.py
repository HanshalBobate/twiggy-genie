"""Section 17 (G3) — Order Tracking & Polling Mechanism Tests (TRACK001-TRACK010)."""
from __future__ import annotations

from pathlib import Path

from app.models.commerce import Order
from app.services.order_simulator import step_order_lifecycle

from .conftest import PROJ_ROOT, make_eval_token


def _auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


class TestOrderTracking:
    def test_TRACK001_to_TRACK005_tracking_reflects_transitions_and_auth(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        other = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        prev = c.post("/api/orders/preview", headers=_auth(tok)).json()
        oid = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=_auth(tok)).json()["id"]

        t1 = c.get(f"/api/orders/{oid}/track", headers=_auth(tok))
        assert t1.status_code == 200 and t1.json()["order"]["status"] == "PLACED"
        assert c.get(f"/api/orders/{oid}/track", headers=_auth(other)).status_code == 404
        assert c.get(f"/api/orders/{oid}/track").status_code == 401

        with isolated_env["session_factory"]() as db:
            ord_obj = db.get(Order, oid)
            step_order_lifecycle(db, ord_obj)  # ACCEPTED
            step_order_lifecycle(db, ord_obj)  # PREPARING

        t2 = c.get(f"/api/orders/{oid}/track", headers=_auth(tok)).json()
        assert t2["order"]["status"] == "PREPARING"
        assert [h["status"] for h in t2["status_history"]] == ["PLACED", "ACCEPTED", "PREPARING"]

    def test_TRACK007_TRACK008_frontend_uses_10s_polling_not_push(self):
        page_src = (PROJ_ROOT / "frontend" / "src" / "app" / "orders" / "[id]" / "page.tsx").read_text(encoding="utf-8")
        assert "setInterval(load, 10000)" in page_src
        assert "WebSocket" not in page_src
        assert "EventSource" not in page_src
        assert "not live GPS" in page_src
