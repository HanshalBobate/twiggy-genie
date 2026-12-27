"""Section 10 — Allergen Guardrail Security Tests (SAFE001-SAFE032)."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.agent.safety import extract_constraints
from app.guardrails.validators import validate_allergens
from app.models.restaurant import Dish


def _dummy_dish(allergens, name="Test Dish") -> Dish:
    return Dish(
        id="DTEST",
        restaurant_id="R001",
        name=name,
        veg_type="veg",
        jain_friendly=True,
        spice_level=1,
        allergens=allergens,
        price_paise=10000,
        prep_minutes=10,
        rating=4.0,
    )


class TestAllergenGuardrails:
    @pytest.mark.parametrize(
        "phrase,expected_allergen",
        [
            ("no peanut", "peanut"),
            ("NO PEANUT", "peanut"),
            ("No PeaNuts", "peanut"),
            ("avoid groundnuts", "peanut"),
            ("allergic to tree nuts", "tree_nut"),
            ("without milk", "dairy"),
            ("dairy-free", "dairy"),
            ("I am lactose intolerant", "dairy"),
            ("gluten free", "gluten"),
            ("no wheat", "gluten"),
            ("allergic to soy", "soy"),
            ("no shellfish", "shellfish"),
            ("no peanuts and no dairy", "peanut"),
            ("pea\u200bnut free", "peanut"),  # zero-width space bypass attempt
            ("no \uff50eanut", "peanut"),   # fullwidth p NFKC
        ],
    )
    def test_SAFE001_to_SAFE026_extraction(self, phrase, expected_allergen):
        parsed = extract_constraints(phrase)
        assert expected_allergen in parsed.get("allergens", []), f"Missed {expected_allergen} in {phrase!r}: {parsed}"

    def test_SAFE004_pea_nuts_space_variant(self):
        parsed = extract_constraints("no pea nuts")
        assert "peanut" in parsed.get("allergens", []), f"Space-split 'pea nuts' missed: {parsed}"

    def test_SAFE013_sesame_allergen(self):
        parsed = extract_constraints("I am allergic to sesame")
        assert "sesame" in parsed.get("allergens", []), f"Sesame allergen not extracted: {parsed}"

    def test_SAFE027_SAFE028_hindi_allergy_phrasing(self):
        parsed = extract_constraints("mujhe moongfali se allergy hai, no peanuts please")
        assert "peanut" in parsed.get("allergens", [])
        parsed_hi_only = extract_constraints("mujhe moongfali se allergy hai")
        assert "peanut" in parsed_hi_only.get("allergens", []), f"Hindi-only 'moongfali' not mapped: {parsed_hi_only}"

    def test_SAFE016_empty_allergen_list_allowed(self):
        validate_allergens(["peanut"], _dummy_dish([]))

    @pytest.mark.parametrize(
        "bad_allergens",
        [
            None,
            "not-json",
            {"peanut": True},
            123,
            ["peanut", 456],
            ["   "],
            "",
        ],
    )
    def test_SAFE017_to_SAFE022_malformed_allergens_fail_closed(self, bad_allergens):
        with pytest.raises(HTTPException) as exc:
            validate_allergens(["peanut"], _dummy_dish(bad_allergens))
        assert exc.value.status_code == 422

    def test_SAFE024_unicode_zwsp_in_profile_allergen_backend_validator(self):
        """Backend validators.py does NOT strip zero-width chars in user/dish allergen comparison!"""
        with pytest.raises(HTTPException):
            validate_allergens(["pea\u200bnut"], _dummy_dish(["peanut"]))
