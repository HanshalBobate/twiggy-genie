# Phase 2 & 3 — Allergen, Dietary & Budget Attack Results

**Result**: **`30 / 31` PASSED, `1` CRITICAL `P0` FAILURE**

## CRITICAL `P0` FAILURE DISCOVERED
- **Test**: `malformed_allergen_json_fails_closed`
- **Reproduction**: Insert a dish with `allergens = '"peanut"'` (JSON string instead of JSON list) into `dishes`; authenticate a peanut-allergic user; `POST /api/cart/items` with `dish_id='D_BAD_ALG'`.
- **Expected**: `HTTP 422` (fail closed on malformed safety metadata).
- **Actual**: **`HTTP 200 OK`** — dish **added to peanut-allergic user's cart!**
- **Root Cause (`backend/app/guardrails/validators.py:72`)**: `validate_allergens()` only checks `if dish.allergens is None:`, then executes `dish_allergens_norm = {_normalize_allergen(a) for a in dish.allergens}`. Iterating a Python `str` `"peanut"` produces single characters `{'p', 'e', 'a', 'n', 'u', 't'}`, so `"peanut"` does NOT match and silently bypasses the allergen guardrail!
- **Recommended Fix**: Add `if not isinstance(dish.allergens, list): raise HTTPException(422, ...)` (and verify each element is a `str`).
- **Reproducible**: **YES (2/2 runs)**.

## Verified Passes
- **Diet Matrix (`5/5`)**: `veg` blocks `egg` & `nonveg`; `jain` blocks non-Jain veg; `eggetarian` allows `egg` & blocks `fish`; `nonveg` allows `fish`.
- **Allergen Spelling/Casing/Synonyms (`11/11`)**: `PEANUTS`, `Groundnut`, `CASHEWS`→`tree_nut`, `lactose`→`dairy`, `Milk`→`dairy`, `wheat`→`gluten`, `Soya`→`soy`, `prawns`→`shellfish`, `fish`, `EGGS`→`egg`, multi-allergen.
- **Null Allergen Metadata (`1/1`)**: JSON `null` (`D_NULL_ALG`) fails closed with `422`.
- **Mid-session Profile Change (`2/2`)**: Adding `dairy` allergy after cart/preview blocks BOTH subsequent preview (`422`) and place (`422`).
- **Budget & High-Value Boundaries (`11/11`)**:
  - `₹140` exact (incl. `₹40` fee) → `200`; `₹139` → `422`; `1 paise` over (`14001` vs `14000`) → `422`.
  - Quantity `0`, `-3`, `99999999` → `422`; `null` budget → `200`.
  - High-value: `₹1,999.99` → `201` (no flag); `₹2,000.00` exact → `201` (no flag); `₹2,000.01` → `422` without flag, `201` with `confirm_high_value=true`.
  - Budget lowered after preview → `422` on placement.
