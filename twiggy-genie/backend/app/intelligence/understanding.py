import re
from typing import Any

from pydantic import BaseModel, Field

from app.agent.safety import extract_constraints

KNOWN_CITIES = [
    "bengaluru",
    "bangalore",
    "mumbai",
    "delhi",
    "hyderabad",
    "chennai",
    "pune",
    "nagpur",
]

CITY_CANON: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "pune": "Pune",
    "nagpur": "Nagpur",
}

KNOWN_CUISINES = [
    "south indian",
    "north indian",
    "chinese",
    "biryani",
    "desserts",
    "seafood",
    "healthy",
    "chaat",
    "italian",
    "street food",
]

DISH_KEYWORDS = [
    "dosa",
    "idli",
    "upma",
    "paneer",
    "biryani",
    "naan",
    "roti",
    "dal",
    "pulao",
    "noodles",
    "fried rice",
    "manchurian",
    "curry",
    "chicken",
    "mutton",
    "fish",
    "prawn",
    "gulab jamun",
    "salad",
    "thali",
    "chaat",
    "pizza",
    "pasta",
    "burger",
    "momos",
    "sandwich",
    "wrap",
]


class StructuredUnderstanding(BaseModel):
    explicit_constraints: dict[str, Any] = Field(default_factory=dict)
    inferred_preferences: dict[str, Any] = Field(default_factory=dict)
    saved_preferences: dict[str, Any] = Field(default_factory=dict)
    session_context: dict[str, Any] = Field(default_factory=dict)
    cuisine: str | None = None
    city: str | None = None
    dish_keywords: list[str] = Field(default_factory=list)
    people_count: int | None = None
    max_budget_paise: int | None = None
    references_history: bool = False
    clarification_needed: bool = False
    clarification_question: str | None = None
    confidence: float = 0.8


def understand_message(
    text: str,
    existing_session: dict[str, Any] | None = None,
    saved_profile: dict[str, Any] | None = None,
) -> StructuredUnderstanding:
    """Parse user message into separated explicit constraints, inferred prefs, and context.

    Reuses Phase 9's negation-aware extract_constraints() without duplicating logic.
    """
    lowered = text.lower()
    extracted = extract_constraints(text, existing_session)

    cuisine: str | None = (existing_session or {}).get("cuisine")
    for c in KNOWN_CUISINES:
        if re.search(rf"\b{re.escape(c)}\b", lowered):
            cuisine = c.title()
            break

    city: str | None = (existing_session or {}).get("city")
    for c in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(c)}\b", lowered):
            city = CITY_CANON[c]
            break

    dishes = [kw for kw in DISH_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lowered)]

    people_count: int | None = None
    ppl_match = re.search(
        r"\b(?:for|order\s+for|group\s+of)\s+(\d+)\s*(?:people|persons|guests|friends|of\s+us)?\b",
        lowered,
    )
    if ppl_match:
        count = int(ppl_match.group(1))
        if 1 <= count <= 50:
            people_count = count

    references_history = bool(
        re.search(
            r"\b(like\s+last\s+time|same\s+as\s+before|usual|previous\s+order|reorder)\b",
            lowered,
        )
    )

    max_budget_paise = (
        int(extracted["max_budget"]) * 100
        if "max_budget" in extracted and extracted["max_budget"] is not None
        else None
    )

    explicit: dict[str, Any] = {}
    for k in ("diet", "allergens", "max_budget", "max_eta_minutes", "spice_preference"):
        if k in extracted:
            explicit[k] = extracted[k]
    if max_budget_paise is not None:
        explicit["max_budget_paise"] = max_budget_paise
    if cuisine:
        explicit["cuisine"] = cuisine
    if city:
        explicit["city"] = city
    if people_count is not None:
        explicit["people_count"] = people_count

    inferred: dict[str, Any] = {}
    if dishes:
        inferred["dish_keywords"] = dishes
    if references_history:
        inferred["references_history"] = True

    clarification_needed = False
    clarification_question: str | None = None
    has_diet_conflict = bool(extracted.get("diet_conflict"))
    has_saved_context = bool(
        saved_profile
        and any(
            saved_profile.get(k) not in (None, "", [])
            for k in ("diet", "city", "budget_paise", "cuisine", "allergens")
        )
    )
    has_session_context = bool(
        existing_session
        and any(
            existing_session.get(k) not in (None, "", [])
            for k in ("diet", "city", "max_budget", "cuisine", "dish_keywords")
        )
    )

    if has_diet_conflict:
        clarification_needed = True
        clarification_question = str(
            extracted.get("diet_conflict_message")
            or "You mentioned conflicting dietary preferences. Which dietary rule should I follow?"
        )
    elif re.fullmatch(
        r"\s*(?:(?:please\s+)?(?:get\s+me|order|find|recommend|suggest|want)\s+)?"
        r"(?:something(?:\s+good|\s+nice|\s+tasty|\s+to\s+eat)?|anything(?:\s+good)?|"
        r"order|food|dinner|lunch|breakfast|what\s+should\s+i\s+eat|i'?m\s+hungry|surprise\s+me)[.!?\s]*",
        lowered,
    ):
        if (
            not explicit.get("cuisine")
            and not explicit.get("diet")
            and not explicit.get("max_budget")
            and not dishes
            and not references_history
            and not has_saved_context
            and not has_session_context
        ):
            clarification_needed = True
            clarification_question = "What cuisine, dish, dietary preference, or budget would you prefer today?"

    confidence = 0.9 if explicit or dishes else (0.5 if clarification_needed else 0.7)

    session_ctx = dict(extracted)
    if cuisine:
        session_ctx["cuisine"] = cuisine
    if city:
        session_ctx["city"] = city
    if dishes:
        session_ctx["dish_keywords"] = dishes
    if people_count is not None:
        session_ctx["people_count"] = people_count

    return StructuredUnderstanding(
        explicit_constraints=explicit,
        inferred_preferences=inferred,
        saved_preferences=dict(saved_profile or {}),
        session_context=session_ctx,
        cuisine=cuisine,
        city=city,
        dish_keywords=dishes,
        people_count=people_count,
        max_budget_paise=max_budget_paise,
        references_history=references_history,
        clarification_needed=clarification_needed,
        clarification_question=clarification_question,
        confidence=confidence,
    )
