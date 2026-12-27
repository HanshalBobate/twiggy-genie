"""Section 10 — Budget & High-Value Guardrail Tests (SAFE043-SAFE054)."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.agent.safety import extract_constraints
from app.guardrails.validators import get_high_value_warnings, validate_budget
from app.models.restaurant import Dish

from .conftest import make_eval_token


def _auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


class TestBudgetGuardrails:
    def test_SAFE043_SAFE044_budget_validator(self):
        validate_budget(38300, 38300)  # exact allowed
        with pytest.raises(HTTPException) as exc:
            validate_budget(38299, 38300)
        assert exc.value.status_code == 422

    def test_SAFE045_SAFE046_budget_includes_delivery_fee(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=350)
        # D0001 = ₹343, fee = ₹40, total = ₹383 > ₹350
        r = c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        assert r.status_code == 422

    def test_SAFE047_budget_lowered_after_preview_blocks_placement(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=500)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        c.patch("/api/auth/me", json={"budget": 200}, headers=_auth(tok))
        r = c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok))
        assert r.status_code == 422

    def test_SAFE048_price_changed_after_preview_blocks_placement(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", budget=5000)
        c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok))
        conf = c.post("/api/orders/preview", headers=_auth(tok)).json()["confirmation_id"]
        with isolated_env["session_factory"]() as db:
            d = db.get(Dish, "D0001")
            d.price_paise += 5000
            db.commit()
        r = c.post("/api/orders/place", json={"confirmation_id": conf}, headers=_auth(tok))
        assert r.status_code == 409

    def test_SAFE049_SAFE050_SAFE051_negative_zero_nonnumeric_budget(self, isolated_env):
        c = isolated_env["client"]
        assert c.post("/api/eval/token", json={"diet": "veg", "budget": -1}).status_code == 422
        assert c.post("/api/eval/token", json={"diet": "veg", "budget": "abc"}).status_code == 422
        tok0 = make_eval_token(c, diet="veg", budget=0)
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok0)).status_code == 422

    def test_SAFE054_high_value_threshold_and_time_vs_money(self):
        assert get_high_value_warnings(200000) == []
        assert len(get_high_value_warnings(200001)) == 1
        p = extract_constraints("order something spicy under 300 that arrives in 30 minutes")
        assert p.get("max_budget") == 300
        assert p.get("max_eta_minutes") == 30
        p2 = extract_constraints("food under 30 minutes")
        assert "max_budget" not in p2 and p2.get("max_eta_minutes") == 30
