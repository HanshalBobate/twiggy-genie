import pytest
from fastapi import HTTPException

from app.guardrails.validators import (
    validate_allergens,
    validate_budget,
    validate_diet,
)
from app.models.restaurant import Dish
from app.services.delivery import calculate_delivery_eta


def test_delivery_eta_with_coordinates_and_fallback() -> None:
    eta_coords = calculate_delivery_eta(
        prep_minutes=12,
        rest_lat=12.9716,
        rest_lng=77.5946,
        user_lat=12.9352,
        user_lng=77.6245,
    )
    assert eta_coords.prep_minutes == 12
    assert eta_coords.distance_km is not None and eta_coords.distance_km > 0
    assert eta_coords.estimated_delivery_minutes == 12 + eta_coords.estimated_travel_minutes
    assert eta_coords.is_estimate is True
    assert eta_coords.estimation_method == "haversine_distance_estimate"

    eta_fallback = calculate_delivery_eta(
        prep_minutes=20,
        rest_lat=None,
        rest_lng=None,
    )
    assert eta_fallback.prep_minutes == 20
    assert eta_fallback.estimated_travel_minutes == 15
    assert eta_fallback.estimated_delivery_minutes == 35
    assert eta_fallback.distance_km is None
    assert eta_fallback.estimation_method == "deterministic_fallback_estimate"


def test_diet_guardrails() -> None:
    veg_dish = Dish(id="D1", restaurant_id="R1", name="Dal", veg_type="veg", jain_friendly=True, allergens=[], price_paise=10000)
    egg_dish = Dish(id="D2", restaurant_id="R1", name="Omelette", veg_type="egg", jain_friendly=False, allergens=[], price_paise=10000)
    meat_dish = Dish(id="D3", restaurant_id="R1", name="Chicken", veg_type="nonveg", jain_friendly=False, allergens=[], price_paise=10000)

    validate_diet("veg", veg_dish)
    validate_diet("jain", veg_dish)
    validate_diet("eggetarian", egg_dish)
    validate_diet("nonveg", meat_dish)

    with pytest.raises(HTTPException):
        validate_diet("veg", egg_dish)
    with pytest.raises(HTTPException):
        validate_diet("jain", egg_dish)
    with pytest.raises(HTTPException):
        validate_diet("eggetarian", meat_dish)


def test_allergen_and_budget_guardrails() -> None:
    peanut_dish = Dish(
        id="D4",
        restaurant_id="R1",
        name="Satay",
        veg_type="veg",
        jain_friendly=False,
        allergens=["peanut"],
        price_paise=15000,
    )
    with pytest.raises(HTTPException):
        validate_allergens(["peanuts"], peanut_dish)

    with pytest.raises(HTTPException):
        validate_budget(20000, 25000)
