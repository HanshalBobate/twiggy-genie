import json
import re
import unicodedata

from fastapi import HTTPException, status

from app.config import settings
from app.models.restaurant import Dish
from app.models.user import UserProfile

SUPPORTED_DATASET_ALLERGENS: frozenset[str] = frozenset(
    {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
)

_ALLERGEN_CANON: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "pea nut": "peanut",
    "pea nuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "moongfali": "peanut",
    "mungfali": "peanut",
    "मूंगफली": "peanut",
    "मूँगफली": "peanut",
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
    "cheese": "dairy",
    "dairy": "dairy",
    "wheat": "gluten",
    "gluten": "gluten",
    "soy": "soy",
    "soya": "soy",
    "egg": "egg",
    "eggs": "egg",
    "sesame": "sesame",
    "sesame seed": "sesame",
    "sesame seeds": "sesame",
    "til": "sesame",
    "तिल": "sesame",
}


def normalize_unicode_text(text: str) -> str:
    """Apply NFKC normalization and strip invisible Unicode format chars (category Cf)."""
    nfkc = unicodedata.normalize("NFKC", text)
    return "".join(ch for ch in nfkc if unicodedata.category(ch) != "Cf")


def canonicalize_allergen(name: str) -> str:
    """Single canonical allergen normalizer shared by intent parser, REST, and MCP."""
    normalized = normalize_unicode_text(name)
    cleaned = re.sub(r"[\s_-]+", " ", normalized.strip().lower())
    if cleaned in _ALLERGEN_CANON:
        return _ALLERGEN_CANON[cleaned]
    collapsed = cleaned.replace(" ", "")
    if collapsed in _ALLERGEN_CANON:
        return _ALLERGEN_CANON[collapsed]
    underscored = cleaned.replace(" ", "_")
    if underscored in _ALLERGEN_CANON:
        return _ALLERGEN_CANON[underscored]
    return underscored.rstrip("s") if len(underscored) > 3 else underscored


def _normalize_allergen(name: str) -> str:
    return canonicalize_allergen(name)


def validate_diet(diet: str, dish: Dish) -> None:
    normalized = normalize_unicode_text(str(diet or "")).strip().lower()
    veg_type = normalize_unicode_text(str(dish.veg_type or "")).strip().lower()
    if veg_type not in {"veg", "egg", "nonveg"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary safety violation: '{dish.name}' has unknown or malformed veg_type.",
        )
    if normalized == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' ({veg_type}) is not suitable for 'veg' diet.",
        )
    if normalized == "jain" and (not dish.jain_friendly or veg_type != "veg"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' is not Jain-friendly.",
        )
    if normalized == "eggetarian" and veg_type not in {"veg", "egg"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dietary violation: '{dish.name}' ({veg_type}) is not suitable for 'eggetarian' diet.",
        )
    if normalized == "vegan":
        if veg_type != "veg":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Dietary violation: '{dish.name}' ({veg_type}) is not suitable for 'vegan' diet.",
            )
        dish_allergens_norm = _parse_dish_allergens(dish.allergens, dish.name)
        if dish_allergens_norm & {"dairy", "egg"}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Dietary violation: '{dish.name}' contains animal-derived allergens ({sorted(dish_allergens_norm & {'dairy', 'egg'})}) and is not vegan.",
            )


def _parse_dish_allergens(raw: object, dish_name: str) -> set[str]:
    """Strictly parse and validate dish allergen metadata; fail closed on any invalid shape."""
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Allergen safety violation: allergen information for '{dish_name}' is unknown.",
        )

    parsed: object = raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Allergen safety violation: allergen metadata for '{dish_name}' is malformed JSON.",
            )

    if not isinstance(parsed, list):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Allergen safety violation: allergen metadata for '{dish_name}' must be a list of strings.",
        )

    normalized: set[str] = set()
    for entry in parsed:
        if not isinstance(entry, str) or not normalize_unicode_text(entry).strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Allergen safety violation: allergen metadata for '{dish_name}' contains an invalid entry.",
            )
        normalized.add(canonicalize_allergen(entry))
    return normalized


def validate_allergens(user_allergens: object, dish: Dish) -> None:
    if user_allergens is None:
        return
    if not isinstance(user_allergens, list):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Allergen safety violation: user allergen constraints must be a list of strings.",
        )
    if not user_allergens:
        return

    parsed_user: list[tuple[str, str]] = []
    for raw_entry in user_allergens:
        if not isinstance(raw_entry, str) or not normalize_unicode_text(raw_entry).strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Allergen safety violation: user allergen constraint contains an invalid or empty entry.",
            )
        canon = canonicalize_allergen(raw_entry)
        parsed_user.append((raw_entry, canon))

    dish_allergens_norm = _parse_dish_allergens(dish.allergens, dish.name)
    for raw_entry, canon in parsed_user:
        if canon not in SUPPORTED_DATASET_ALLERGENS:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Allergen safety violation: dataset metadata does not guarantee '{canon}' "
                    f"absence for '{dish.name}' (cannot safely verify allergen '{raw_entry}')."
                ),
            )
        if canon in dish_allergens_norm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Allergen violation: '{dish.name}' contains '{canon}'.",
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
