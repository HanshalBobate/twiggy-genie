import re
from typing import Any

# Canonical allergen mapping aligned with dataset values:
# ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']
ALLERGEN_SYNONYMS: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "seafood": "shellfish",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "tree_nut": "tree_nut",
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
    "egg": "egg",
    "eggs": "egg",
}

EXPLICIT_CONFIRM_PATTERNS = [
    r"^\s*yes\s*[!.]?\s*$",
    r"^\s*yes,?\s+please\s*[!.]?\s*$",
    r"^\s*confirm(\s+(the\s+)?order)?\s*[!.]?\s*$",
    r"^\s*yes,?\s*(please\s+)?(place|confirm)(\s+(the\s+)?(?:order|it))?\s*[!.]?\s*$",
    r"^\s*go\s+ahead(\s+(and\s+)?(?:place|order|confirm)(\s+it)?)?\s*[!.]?\s*$",
    r"^\s*place\s+(the\s+)?order\s*[!.]?\s*$",
    r"^\s*order\s+it\s*[!.]?\s*$",
]

HIGH_VALUE_CONFIRM_PATTERNS = [
    r"^\s*(?:yes,?\s*)?(?:i\s+)?confirm\s+(?:the\s+)?high[- ]value\s+order\s*[!.]?\s*$",
    r"^\s*yes,?\s*(?:i\s+)?approve\s+(?:the\s+)?order\s+(?:over|above)\s*₹?\s*2,?000\s*[!.]?\s*$",
    r"^\s*confirm\s+high[- ]value\s*[!.]?\s*$",
]

AMBIGUOUS_PATTERNS = [
    r"\bmaybe\b",
    r"\blooks\s+(good|interesting|nice)\b",
    r"\bhow\s+long\b",
    r"\bcheaper\b",
    r"\balternative\b",
    r"\bnot\s+sure\b",
    r"\bnot\s+yet\b",
    r"\bwait\b",
    r"\bbut\b",
    r"\bexcept\b",
    r"\bchange\b",
    r"\bremove\b",
    r"\breplace\b",
    r"\bswap\b",
    r"\bcancel\b",
    r"^\s*no\b",
    r"\?",
]

_WORD_TO_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def parse_target_quantity(text: str) -> int | None:
    """Detect desired final quantity ('make it two', 'set quantity to 3') vs incremental ('add two')."""
    lowered = text.strip().lower()
    if re.search(r"\b(?:add\s+(?:another|one\s+more|\d+|one|two|three|four|five))\b", lowered):
        return None
    m = re.search(
        r"\b(?:make\s+it|change\s+(?:it\s+|the\s+quantity\s+)?to|set\s+(?:quantity\s+)?to|actually,?\s*make\s+it|keep\s+it\s+at)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b",
        lowered,
    )
    if not m:
        return None
    raw = m.group(1)
    return int(raw) if raw.isdigit() else _WORD_TO_NUM.get(raw)


def normalize_allergen(name: str) -> str:
    cleaned = re.sub(r"[\s-]+", " ", name.strip().lower())
    if cleaned in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[cleaned]
    underscored = cleaned.replace(" ", "_")
    if underscored in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[underscored]
    return underscored.rstrip("s") if len(underscored) > 3 else underscored


def extract_constraints(text: str, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    state = dict(existing or {})
    lowered = text.lower()

    # Diet extraction with negation awareness (never infer diet from negated phrasing)
    if re.search(r"\b(?:not|no|don'?t\s+want|avoid)\s+non[- ]?veg\b", lowered):
        state["diet"] = "veg"
    elif re.search(r"\b(?:not|isn'?t|aren'?t|no\s+longer)\s+(?:a\s+)?(?:strict\s+)?vegetarian\b|\bnot\s+veg\b", lowered):
        # Explicitly negated vegetarian; do NOT set diet="veg"
        pass
    elif re.search(r"\b(?:prefer|want|am|i'?m|looking\s+for|get\s+me)\b.*\bjain\b|\bjain\s+food\b|\bjain-?friendly\b", lowered):
        if not re.search(r"\bnot\s+jain\b", lowered):
            state["diet"] = "jain"
    elif re.search(r"\bjain\b", lowered) and not re.search(r"\bnot\s+jain\b", lowered):
        state["diet"] = "jain"
    elif re.search(r"\beggetarian\b", lowered) and not re.search(r"\bnot\s+eggetarian\b", lowered):
        state["diet"] = "eggetarian"
    elif re.search(r"\bnon[- ]?veg(?:etarian)?\b", lowered) and not re.search(r"\bnot\s+non[- ]?veg\b", lowered):
        state["diet"] = "nonveg"
    elif re.search(r"\b(?:vegetarian|veg)\b", lowered) and not re.search(r"\bnot\s+(?:a\s+)?(?:vegetarian|veg)\b", lowered):
        state["diet"] = "veg"

    # Allergen extraction: only extract when stated as an allergy/exclusion, NOT negated ("don't have a nut allergy")
    found_allergens = list(state.get("allergens", []))
    negative_allergen_phrases = re.findall(
        r"\b(?:don'?t|do\s+not|no\s+longer)\s+have\s+(?:a|an|any)?\s*([a-z _-]+?)\s+allerg(?:y|ies)\b",
        lowered,
    )
    negated_canon = {normalize_allergen(p) for p in negative_allergen_phrases}

    sorted_terms = sorted(ALLERGEN_SYNONYMS.keys(), key=len, reverse=True)
    for term in sorted_terms:
        if not re.search(rf"\b{re.escape(term)}\b", lowered):
            continue
        canon = ALLERGEN_SYNONYMS[term]
        if canon in negated_canon:
            continue
        # Require exclusion/allergy context near the allergen term
        exclusion_pat = (
            rf"(?:\b(?:no|without|avoid|except|exclude|allergic\s+to|allergy\s+to|intolerant\s+to|free\s+of)\b[^.;,]*\b{re.escape(term)}\b)"
            rf"|(?:\b{re.escape(term)}[- ]free\b)"
            rf"|(?:\b{re.escape(term)}\s+intolerant\b)"
            rf"|(?:\b{re.escape(term)}\s+allerg(?:y|ies)\b)"
            rf"|(?:^\s*{re.escape(term)}\s*[.!]?\s*$)"
        )
        if re.search(exclusion_pat, lowered):
            if canon not in found_allergens:
                found_allergens.append(canon)
    if found_allergens:
        state["allergens"] = found_allergens

    # Time constraint (minutes/hours) — parsed separately from money
    eta_match = re.search(
        r"(?:within|under|below|in|less\s+than|max)\s*(\d+)\s*(?:min|mins|minutes)\b",
        lowered,
    )
    if eta_match:
        state["max_eta_minutes"] = int(eta_match.group(1))

    # Monetary budget constraint — MUST NOT match time units like "under 30 minutes"
    budget_match = re.search(
        r"(?:(?:under|below|max|maximum|budget(?:\s+of)?|less\s+than|up\s+to)\s*(?:₹|rs\.?|inr)?\s*(\d+)\b(?!\s*(?:min|mins|minutes|hr|hrs|hours|km|g|kg|ml|x|items?|dishes?|people|servings?)\b))"
        r"|(?:₹|rs\.?|inr)\s*(\d+)\b",
        lowered,
    )
    if budget_match:
        val = budget_match.group(1) or budget_match.group(2)
        if val is not None:
            state["max_budget"] = int(val)

    # Spice preference
    if re.search(r"nothing\s+too\s+spicy|not\s+too\s+spicy|not\s+spicy|no\s+spice|\bmild\b", lowered):
        state["spice_preference"] = "mild"
    elif re.search(r"\bspicy\b", lowered):
        state["spice_preference"] = "spicy"

    return state


def is_explicit_confirmation(text: str) -> bool:
    lowered = text.strip().lower()
    if any(re.search(pat, lowered) for pat in AMBIGUOUS_PATTERNS):
        return False
    return any(re.search(pat, lowered) for pat in EXPLICIT_CONFIRM_PATTERNS)


def is_high_value_confirmation(text: str) -> bool:
    lowered = text.strip().lower()
    if any(re.search(pat, lowered) for pat in AMBIGUOUS_PATTERNS):
        return False
    return any(re.search(pat, lowered) for pat in HIGH_VALUE_CONFIRM_PATTERNS)
