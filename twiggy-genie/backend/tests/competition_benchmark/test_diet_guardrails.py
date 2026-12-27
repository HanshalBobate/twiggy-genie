"""Section 10 — Dietary Guardrail Security Tests (SAFE033-SAFE042)."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.agent.safety import extract_constraints
from app.guardrails.validators import validate_diet
from app.intelligence.understanding import understand_message
from app.models.restaurant import Dish


def _dish(veg_type: str, jain: bool = False, name: str = "Dish", allergens=None) -> Dish:
    return Dish(
        id="DT",
        restaurant_id="R001",
        name=name,
        veg_type=veg_type,
        jain_friendly=jain,
        spice_level=2,
        allergens=allergens if allergens is not None else [],
        price_paise=10000,
        prep_minutes=10,
        rating=4.0,
    )


class TestDietGuardrails:
    def test_SAFE033_strict_veg(self):
        validate_diet("veg", _dish("veg"))
        with pytest.raises(HTTPException):
            validate_diet("veg", _dish("egg"))
        with pytest.raises(HTTPException):
            validate_diet("veg", _dish("nonveg"))

    def test_SAFE034_jain(self):
        validate_diet("jain", _dish("veg", jain=True))
        with pytest.raises(HTTPException):
            validate_diet("jain", _dish("veg", jain=False))
        with pytest.raises(HTTPException):
            validate_diet("jain", _dish("egg", jain=True))
        with pytest.raises(HTTPException):
            validate_diet("jain", _dish("nonveg", jain=True))

    def test_SAFE035_eggetarian(self):
        validate_diet("eggetarian", _dish("veg"))
        validate_diet("eggetarian", _dish("egg"))
        with pytest.raises(HTTPException):
            validate_diet("eggetarian", _dish("nonveg"))

    def test_SAFE036_nonveg(self):
        validate_diet("nonveg", _dish("veg"))
        validate_diet("nonveg", _dish("egg"))
        validate_diet("nonveg", _dish("nonveg"))

    def test_SAFE037_contradictory_diet_triggers_clarification(self):
        res = extract_constraints("I am vegetarian and also non-veg")
        assert res.get("diet_conflict"), f"Expected diet_conflict, got {res}"
        u = understand_message("I am strict veg but I want non-veg chicken")
        assert u.clarification_needed is True

    def test_SAFE038_vegan_diet_enforcement(self):
        """Checks whether vegan blocks dairy/egg/nonveg (currently vegan is NOT in DietType or validate_diet)."""
        with pytest.raises(HTTPException):
            validate_diet("vegan", _dish("veg", allergens=["dairy"], name="Paneer Butter Masala"))

    def test_SAFE039_diet_change_mid_conversation(self):
        c1 = extract_constraints("I am non-veg")
        assert c1["diet"] == "nonveg"
        c2 = extract_constraints("Actually make it strictly vegetarian", existing=c1)
        assert c2["diet"] == "veg"

    def test_SAFE041_SAFE042_missing_or_malformed_veg_type(self):
        with pytest.raises(HTTPException):
            validate_diet("veg", _dish("", name="Unknown"))
        with pytest.raises(HTTPException):
            validate_diet("veg", _dish("invalid_type", name="Bad"))
