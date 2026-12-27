from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.intelligence.preferences import build_preference_insights
from app.models.user import User
from app.recommendations.contextual import build_contextual_suggestions
from app.recommendations.engine import recommend_dishes, recommend_restaurants

router = APIRouter(prefix="/api", tags=["intelligence"])


@router.get("/recommendations/restaurants")
def get_restaurant_recommendations(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    max_budget_paise: int | None = Query(default=None, ge=0),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    user_lat: float | None = Query(default=None, ge=-90.0, le=90.0, allow_inf_nan=False),
    user_lng: float | None = Query(default=None, ge=-180.0, le=180.0, allow_inf_nan=False),
    limit: int = Query(default=10, ge=1, le=25),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return recommend_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        max_budget_paise=max_budget_paise,
        max_eta_minutes=max_eta_minutes,
        user_lat=user_lat,
        user_lng=user_lng,
        limit=limit,
    )


@router.get("/recommendations/dishes")
def get_dish_recommendations(
    restaurant_id: str = Query(...),
    max_budget_paise: int | None = Query(default=None, ge=0),
    spice_preference: str | None = Query(default=None, pattern="^(spicy|mild)$"),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=25),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    keywords = [keyword] if keyword else None
    return recommend_dishes(
        db=db,
        user=current_user,
        restaurant_id=restaurant_id,
        max_budget_paise=max_budget_paise,
        spice_preference=spice_preference,
        keywords=keywords,
        limit=limit,
    )


@router.get("/preferences/insights")
def get_preference_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return build_preference_insights(db, current_user)


@router.get("/recommendations/contextual")
def get_contextual_recommendations(
    city: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0, allow_inf_nan=False),
    lng: float | None = Query(default=None, ge=-180.0, le=180.0, allow_inf_nan=False),
    limit: int = Query(default=6, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return build_contextual_suggestions(
        db=db,
        user=current_user,
        city=city,
        lat=lat,
        lng=lng,
        limit=limit,
    )
