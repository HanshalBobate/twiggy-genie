import re

from fastapi import HTTPException, status

from app.config import settings
from app.models.restaurant import Dish
from app.models.user import UserProfile

_ALLERGEN_CANON: dict[str, str] = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "seafood": "shellfish",
    "milk": "dairy",
    "lactose": "dairy",
    "wheat": "gluten",
    "soya": "soy",
    "eggs": "egg",
}


def _normalize_allergen(name: str) -> str:
    cleaned = re.sub(r"[\s-]+", " ", name.strip().lower())
    if cleaned in _ALLERGEN_CANON:
        return _ALLERGEN_CANON[cleaned]
    underscored = cleaned.replace(" ", "_")
    if underscored in _ALLERGEN_CANON:
        return _ALLERGEN_CANON[underscored]
    return underscored.rstrip("s") if len(underscored) > 3 else underscored


def validate_diet(diet: str, dish: Dish) -> None:
    normalized = diet.strip().lower()
    if normalized == "veg" and dish.veg_type != "veg":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' ({dish.veg_type}) is not suitable for 'veg' diet.",
        )
    if normalized == "jain" and (not dish.jain_friendly or dish.veg_type != "veg"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' is not Jain-friendly.",
        )
    if normalized == "eggetarian" and dish.veg_type not in {"veg", "egg"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' ({dish.veg_type}) is not suitable for 'eggetarian' diet.",
        )


def validate_allergens(user_allergens: list[str], dish: Dish) -> None:
    if not user_allergens:
        return
    if dish.allergens is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Allergen safety violation: allergen information for '{dish.name}' is unknown.",
        )

    dish_allergens_norm = {_normalize_allergen(a) for a in dish.allergens}
    for allergen in user_allergens:
        if _normalize_allergen(allergen) in dish_allergens_norm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Allergen violation: '{dish.name}' contains '{allergen}'.",
            )


def validate_budget(user_budget_paise: int | None, projected_total_paise: int) -> None:
    if user_budget_paise is not None and projected_total_paise > user_budget_paise:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Budget exceeded: projected total {projected_total_paise} paise "
                f"exceeds user budget of {user_budget_paise} paise."
            ),
        )


def validate_dish_for_profile(profile: UserProfile | None, dish: Dish) -> None:
    if profile is None:
        return
    validate_diet(profile.diet, dish)
    validate_allergens(profile.allergens or [], dish)


def get_high_value_warnings(total_paise: int) -> list[str]:
    if total_paise > settings.high_value_order_threshold_paise:
        return [
            f"Order total ({total_paise / 100:.2f} INR) exceeds ₹2,000 and requires explicit high-value confirmation."
        ]
    return []
