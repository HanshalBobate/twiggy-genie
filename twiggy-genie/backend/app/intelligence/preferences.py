from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.commerce import Order
from app.models.restaurant import Restaurant
from app.models.user import User


def build_preference_insights(db: Session, user: User) -> dict[str, Any]:
    """Compute explainable preference memory strictly from real past orders & explicit profile.

    Never stores raw conversation transcripts and never overrides explicit profile rules.
    """
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.user_id == user.id, Order.status != "CANCELLED")
            .order_by(Order.created_at.desc())
            .limit(50)
        ).all()
    )

    cuisine_counter: Counter[str] = Counter()
    restaurant_counter: Counter[str] = Counter()
    dish_counter: Counter[str] = Counter()
    totals_paise: list[int] = []

    for order in orders:
        totals_paise.append(order.total_paise)
        if order.restaurant_id:
            rest = db.get(Restaurant, order.restaurant_id)
            if rest is not None:
                cuisine_counter[rest.cuisine] += 1
                restaurant_counter[rest.id] += 1
        for item in order.items:
            dish_counter[item.dish_name] += item.quantity

    order_count = len(orders)
    # Require sufficient evidence (>= 2 orders) before high confidence
    confidence = round(min(1.0, order_count / 5.0), 2) if order_count > 0 else 0.0
    avg_budget_paise = int(sum(totals_paise) / len(totals_paise)) if totals_paise else None

    explicit_profile = {
        "diet": user.profile.diet if user.profile else "veg",
        "allergens": list(user.profile.allergens or []) if user.profile else [],
        "city": user.profile.city if user.profile else None,
        "budget_paise": user.profile.budget_paise if user.profile else None,
    }

    return {
        "explicit_profile": explicit_profile,
        "evidence_order_count": order_count,
        "confidence": confidence,
        "top_cuisines": [{"cuisine": k, "count": v} for k, v in cuisine_counter.most_common(3)],
        "favorite_restaurants": [
            {"restaurant_id": k, "count": v} for k, v in restaurant_counter.most_common(3)
        ],
        "frequently_ordered_dishes": [
            {"dish_name": k, "quantity": v} for k, v in dish_counter.most_common(5)
        ],
        "typical_order_total_paise": avg_budget_paise,
    }
