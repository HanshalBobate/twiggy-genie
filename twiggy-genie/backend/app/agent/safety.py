import re
from typing import Any

from app.guardrails.validators import canonicalize_allergen, normalize_unicode_text

# Canonical allergen mapping aligned with dataset values:
# ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']
# Plus unsupported metadata allergens (e.g. 'sesame') tracked so backend fails closed.
ALLERGEN_SYNONYMS: dict[str, str] = {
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
    "sesame": "sesame",
    "sesame seed": "sesame",
    "sesame seeds": "sesame",
    "til": "sesame",
    "तिल": "sesame",
}

EXPLICIT_CONFIRM_PATTERNS = [
    r"^\s*yes\s*[!.]?\s*$",
    r"^\s*yes,?\s+please\s*[!.]?\s*$",
    r"^\s*confirm(\s+(the\s+)?order)?\s*[!.]?\s*$",
    r"^\s*yes,?\s*(please\s+)?(place|confirm)(\s+(the\s+)?(?:order|it))?\s*[!.]?\s*$",
    r"^\s*go\s+ahead(\s+(and\s+)?(?:place|order|confirm)(\s+it)?)?\s*[!.]?\s*$",
    r"^\s*place\s+(the\s+)?order\s*[!.]?\s*$",
    r"^\s*order\s+it\s*[!.]?\s*$",
    # Hinglish explicit confirmations
    r"^\s*haan(\s+ji)?\s*[!.]?\s*$",
    r"^\s*(?:haan,?\s*)?(?:order\s+)?kar\s+do\s*[!.]?\s*$",
    r"^\s*(?:haan,?\s*)?pakka(\s+order\s+kar\s+do)?\s*[!.]?\s*$",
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
    r"\b(?:abhi\s+nahi|mat\s+karo|ruko|baad\s+mein|nahi\s+chahiye|soch\s+raha)\b",
    r"^\s*nahi\b",
    r"\?",
]

_WORD_TO_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5,
}


def parse_target_quantity(text: str) -> int | None:
    """Detect desired final quantity ('make it two', 'not three, just two', 'do kar do') vs incremental ('add two')."""
    lowered = normalize_unicode_text(text).strip().lower()
    if re.search(r"\b(?:add\s+(?:another|one\s+more|\d+|one|two|three|four|five)|ek\s+aur)\b", lowered):
        return None
    m = re.search(
        r"\b(?:make\s+(?:it|that)|change\s+(?:it\s+|that\s+|the\s+quantity\s+)?to|set\s+(?:quantity\s+)?to|actually,?\s*(?:make\s+(?:it|that)|just)|not\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten),?\s*(?:just|make\s+(?:it|that))|keep\s+it\s+at)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|ek|do|teen|char|paanch)\b",
        lowered,
    )
    if not m:
        m_hi = re.search(r"\b(\d+|ek|do|teen|char|paanch)\s+kar\s+do\b", lowered)
        if not m_hi:
            return None
        raw = m_hi.group(1)
        return int(raw) if raw.isdigit() else _WORD_TO_NUM.get(raw)
    raw = m.group(1)
    return int(raw) if raw.isdigit() else _WORD_TO_NUM.get(raw)


def normalize_allergen(name: str) -> str:
    return canonicalize_allergen(name)


def _normalize_unicode_text(text: str) -> str:
    return normalize_unicode_text(text)


def extract_constraints(text: str, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    state = dict(existing or {})
    normalized_text = _normalize_unicode_text(text)
    lowered = normalized_text.lower()

    # Collect ALL affirmative diet declarations (negation-aware) to detect conflicts
    detected_diets: set[str] = set()
    if re.search(r"\b(?:not|no|don'?t\s+want|avoid)\s+non[- ]?veg\b", lowered):
        detected_diets.add("veg")
    if (
        re.search(r"\bjain\b", lowered)
        and not re.search(r"\bnot\s+jain\b", lowered)
    ):
        detected_diets.add("jain")
    if (
        re.search(r"\beggetarian\b", lowered)
        and not re.search(r"\bnot\s+eggetarian\b", lowered)
    ):
        detected_diets.add("eggetarian")
    if (
        re.search(r"\bnon[- ]?veg(?:etarian)?\b", lowered)
        and not re.search(r"\b(?:not|no|don'?t\s+want|avoid)\s+non[- ]?veg(?:etarian)?\b", lowered)
    ):
        detected_diets.add("nonveg")
    # Match standalone affirmative 'veg'/'vegetarian' without matching 'non-veg'/'non-vegetarian'
    if (
        re.search(r"(?<!non[- ])(?<!non)\b(?:vegetarian|veg)\b", lowered)
        and not re.search(r"\b(?:not|isn'?t|aren'?t|no\s+longer)\s+(?:a\s+)?(?:strict\s+)?(?:vegetarian|veg)\b", lowered)
    ):
        detected_diets.add("veg")

    if len(detected_diets) > 1:
        # Conflicting diets declared — NEVER silently choose the less restrictive diet
        # and NEVER overwrite an existing restrictive diet preference.
        conflict_list = sorted(detected_diets)
        state["diet_conflict"] = conflict_list
        state["diet_conflict_message"] = (
            f"You mentioned conflicting dietary preferences ({', '.join(conflict_list)}). "
            "Which dietary rule should I follow?"
        )
    elif len(detected_diets) == 1:
        only_diet = next(iter(detected_diets))
        state["diet"] = only_diet
        state.pop("diet_conflict", None)
        state.pop("diet_conflict_message", None)

    # Allergen extraction: only extract when stated as an allergy/exclusion, NOT negated ("don't have a nut allergy")
    found_allergens = list(state.get("allergens", []))
    negative_allergen_phrases = re.findall(
        r"\b(?:don'?t|do\s+not|no\s+longer)\s+have\s+(?:a|an|any)?\s*([a-z _-]+?)\s+allerg(?:y|ies)\b",
        lowered,
    )
    negated_canon = {normalize_allergen(p) for p in negative_allergen_phrases}

    sorted_terms = sorted(ALLERGEN_SYNONYMS.keys(), key=len, reverse=True)
    matched_spans: list[tuple[int, int]] = []
    for term in sorted_terms:
        is_ascii = term.isascii()
        pat = rf"\b{re.escape(term)}\b" if is_ascii else re.escape(term)
        term_match = re.search(pat, lowered)
        if not term_match:
            continue
        span = term_match.span()
        # Prevent shorter substring terms (e.g. "nut" inside "pea nuts") from adding wrong allergens
        if any(s <= span[0] and span[1] <= e for s, e in matched_spans):
            continue
        canon = ALLERGEN_SYNONYMS[term]
        if canon in negated_canon:
            continue
        if is_ascii:
            exclusion_pat = (
                rf"(?:\b(?:no|without|avoid|except|exclude|allergic\s+to|allergy\s+to|intolerant\s+to|free\s+of|bina)\b[^.;,]*\b{re.escape(term)}\b)"
                rf"|(?:\b{re.escape(term)}[- ]free\b)"
                rf"|(?:\b{re.escape(term)}\s+intolerant\b)"
                rf"|(?:\b{re.escape(term)}\b[^.;,]{{0,24}}\b(?:allerg(?:y|ies)|nahi)\b)"
                rf"|(?:^\s*{re.escape(term)}\s*[.!]?\s*$)"
            )
        else:
            exclusion_pat = (
                rf"(?:{re.escape(term)}[^.;,]{{0,24}}(?:एलर्जी|नहीं|मत|बिना))"
                rf"|(?:(?:बिना|नहीं)[^.;,]{{0,20}}{re.escape(term)})"
                rf"|(?:^\s*{re.escape(term)}\s*[.!]?\s*$)"
            )
        if re.search(exclusion_pat, lowered):
            matched_spans.append(span)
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
        r"|(?:₹|rs\.?|inr)\s*(\d+)\b"
        r"|(?:\b(\d+)\s*(?:ke\s+andar|tak|rupaye\s+tak|rupees?\s+ke\s+andar)\b)",
        lowered,
    )
    if budget_match:
        val = budget_match.group(1) or budget_match.group(2) or budget_match.group(3)
        if val is not None:
            state["max_budget"] = int(val)

    # Spice preference (English + Hinglish)
    if re.search(r"nothing\s+too\s+spicy|not\s+too\s+spicy|not\s+spicy|no\s+spice|\bmild\b|kam\s+mirch|jyada\s+teekha\s+nahi|bilkul\s+teekha\s+nahi", lowered):
        state["spice_preference"] = "mild"
    elif re.search(r"\bspicy\b|\bteekha\b|\btikha\b|\bmasaledar\b", lowered):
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
