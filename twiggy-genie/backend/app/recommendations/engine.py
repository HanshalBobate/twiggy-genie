from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.guardrails.validators import validate_allergens, validate_diet
from app.intelligence.preferences import build_preference_insights
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.recommendations.config import DEFAULT_WEIGHTS, RankingWeights
from app.services.delivery import calculate_delivery_eta


def _is_dish_safe(user: User, dish: Dish) -> bool:
    if user.profile is None:
        return True
    try:
        validate_diet(user.profile.diet, dish)
        validate_allergens(user.profile.allergens or [], dish)
        return True
    except HTTPException:
        return False


def recommend_restaurants(
    db: Session,
    user: User,
    city: str | None = None,
    cuisine: str | None = None,
    max_budget_paise: int | None = None,
    max_eta_minutes: int | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    limit: int = 10,
    weights: RankingWeights = DEFAULT_WEIGHTS,
) -> dict[str, Any]:
    """Deterministic safety filtering first, then weighted explainable ranking."""
    insights = build_preference_insights(db, user)
    fav_cuisines = {c["cuisine"].lower() for c in insights["top_cuisines"]}
    fav_rest_ids = {r["restaurant_id"] for r in insights["favorite_restaurants"]}

    effective_city = city or (user.profile.city if user.profile else None)
    effective_budget = (
        max_budget_paise
        if max_budget_paise is not None
        else (user.profile.budget_paise if user.profile else None)
    )

    stmt = select(Restaurant).where(Restaurant.is_open.is_(True))
    if effective_city:
        stmt = stmt.where(Restaurant.city.ilike(effective_city))
    restaurants = list(db.scalars(stmt.order_by(Restaurant.id)).all())

    rejected_reasons: dict[str, int] = {"no_safe_dishes": 0, "over_eta": 0}
    ranked: list[dict[str, Any]] = []

    for rest in restaurants:
        dishes = list(db.scalars(select(Dish).where(Dish.restaurant_id == rest.id)).all())
        safe_dishes = [d for d in dishes if _is_dish_safe(user, d)]
        if effective_budget is not None:
            budget_safe = [d for d in safe_dishes if d.price_paise <= effective_budget]
        else:
            budget_safe = safe_dishes

        if not budget_safe:
            rejected_reasons["no_safe_dishes"] += 1
            continue

        min_prep = min((d.prep_minutes or 15) for d in budget_safe)
        eta = calculate_delivery_eta(
            prep_minutes=min_prep,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=user_lat,
            user_lng=user_lng,
        )
        if max_eta_minutes is not None and eta.estimated_delivery_minutes > max_eta_minutes:
            rejected_reasons["over_eta"] += 1
            continue

        matching: list[str] = []
        trade_offs: list[str] = []

        # Preference relevance (0..1)
        pref_score = 0.0
        if rest.id in fav_rest_ids:
            pref_score = 1.0
            matching.append("Previously ordered favorite restaurant")
        elif rest.cuisine.lower() in fav_cuisines:
            pref_score = 0.7
            matching.append(f"Matches preferred cuisine ({rest.cuisine})")

        # Budget fit (0..1)
        min_price = min(d.price_paise for d in budget_safe)
        if effective_budget and effective_budget > 0:
            ratio = min_price / effective_budget
            budget_score = max(0.0, min(1.0, 1.0 - (ratio * 0.5)))
            matching.append(f"Safe dishes from ₹{min_price / 100:.0f} (within ₹{effective_budget / 100:.0f})")
        else:
            budget_score = 0.5

        # ETA score (0..1)
        eta_mins = eta.estimated_delivery_minutes
        eta_score = max(0.0, min(1.0, 1.0 - ((eta_mins - 15) / 45.0)))
        if eta_mins <= 30:
            matching.append(f"Estimated delivery ~{eta_mins} mins")
        elif eta_mins > 40:
            trade_offs.append(f"Longer estimated delivery (~{eta_mins} mins)")

        # Cuisine match (0..1)
        if cuisine:
            if rest.cuisine.lower() == cuisine.lower():
                cuisine_score = 1.0
                matching.append(f"Matches requested cuisine ({rest.cuisine})")
            else:
                cuisine_score = 0.2
                trade_offs.append(f"Different cuisine ({rest.cuisine})")
        else:
            cuisine_score = 0.5

        # Rating (0..1) — do not invent missing ratings
        if rest.rating is not None:
            rating_score = max(0.0, min(1.0, rest.rating / 5.0))
            if rest.rating >= 4.2:
                matching.append(f"Rated {rest.rating:.1f}/5")
        else:
            rating_score = 0.0
            trade_offs.append("Rating unavailable")

        # Distance (0..1) — do not invent missing distances
        if eta.distance_km is not None:
            dist_score = max(0.0, min(1.0, 1.0 - (eta.distance_km / 15.0)))
        else:
            dist_score = 0.0

        total_score = round(
            (
                pref_score * weights.preference_relevance
                + budget_score * weights.budget_fit
                + eta_score * weights.delivery_eta
                + cuisine_score * weights.cuisine_match
                + rating_score * weights.rating
                + dist_score * weights.distance
            ),
            4,
        )

        if user.profile is not None:
            matching.insert(0, f"Has {len(budget_safe)} safe {user.profile.diet} dish(es)")

        ranked.append(
            {
                "restaurant": {
                    "id": rest.id,
                    "name": rest.name,
                    "city": rest.city,
                    "cuisine": rest.cuisine,
                    "rating": rest.rating,
                    "price_band": rest.price_band,
                    "is_open": rest.is_open,
                },
                "score": total_score,
                "estimated_delivery_minutes": eta_mins,
                "distance_km": eta.distance_km,
                "estimation_method": eta.estimation_method,
                "safe_dish_count": len(budget_safe),
                "min_safe_price_paise": min_price,
                "matching_constraints": matching,
                "trade_offs": trade_offs,
                "explanation": "Recommended because: " + "; ".join(matching) if matching else "Eligible open restaurant.",
            }
        )

    ranked.sort(key=lambda x: (-x["score"], x["estimated_delivery_minutes"]))
    return {
        "candidates_considered": len(restaurants),
        "rejected_summary": rejected_reasons,
        "recommendations": ranked[: max(1, min(limit, 25))],
    }


def recommend_dishes(
    db: Session,
    user: User,
    restaurant_id: str,
    max_budget_paise: int | None = None,
    spice_preference: str | None = None,
    keywords: list[str] | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    rest = db.get(Restaurant, restaurant_id)
    if rest is None or not rest.is_open:
        return {"restaurant_id": restaurant_id, "recommendations": [], "rejected_count": 0}

    dishes = list(db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id)).all())
    kw_list = [k.lower() for k in (keywords or [])]
    rejected = 0
    scored: list[dict[str, Any]] = []

    for d in dishes:
        if not _is_dish_safe(user, d):
            rejected += 1
            continue
        if max_budget_paise is not None and d.price_paise > max_budget_paise:
            rejected += 1
            continue

        reasons: list[str] = []
        score = 0.0
        if user.profile is not None:
            reasons.append(f"Safe for {user.profile.diet} diet")
            score += 0.3

        if spice_preference == "spicy" and d.spice_level is not None and d.spice_level >= 4:
            score += 0.3
            reasons.append(f"Spicy (level {d.spice_level}/5)")
        elif spice_preference == "mild" and d.spice_level is not None and d.spice_level <= 2:
            score += 0.3
            reasons.append(f"Mild spice (level {d.spice_level}/5)")

        if kw_list and any(kw in d.name.lower() for kw in kw_list):
            score += 0.25
            reasons.append("Matches dish keyword")

        if d.rating is not None:
            score += (d.rating / 5.0) * 0.15
            reasons.append(f"Rated {d.rating:.1f}/5")

        scored.append(
            {
                "dish": {
                    "id": d.id,
                    "name": d.name,
                    "veg_type": d.veg_type,
                    "jain_friendly": d.jain_friendly,
                    "spice_level": d.spice_level,
                    "allergens": d.allergens,
                    "price_paise": d.price_paise,
                    "prep_minutes": d.prep_minutes,
                    "rating": d.rating,
                },
                "score": round(score, 4),
                "explanation": "; ".join(reasons) if reasons else "Eligible menu item",
            }
        )

    scored.sort(key=lambda x: (-x["score"], x["dish"]["price_paise"]))
    return {
        "restaurant_id": restaurant_id,
        "rejected_count": rejected,
        "recommendations": scored[: max(1, min(limit, 25))],
    }
