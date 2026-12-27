from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.restaurant import Dish, Restaurant
from app.schemas.commerce import (
    DeliveryEstimateOut,
    DishOut,
    PaginatedDishes,
    PaginatedRestaurants,
    RestaurantOut,
)
from app.services.delivery import (
    calculate_delivery_eta,
    get_restaurant_prep_minutes,
    is_restaurant_effectively_open,
)

router = APIRouter(prefix="/api", tags=["commerce"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/restaurants", response_model=PaginatedRestaurants)
def list_restaurants(
    query: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=100),
    cuisine: str | None = Query(default=None, max_length=100),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    price_band: int | None = Query(default=None, ge=1, le=4),
    is_open: bool | None = Query(default=None),
    veg_available: bool | None = Query(default=None),
    user_lat: float | None = Query(default=None, ge=-90.0, le=90.0, allow_inf_nan=False),
    user_lng: float | None = Query(default=None, ge=-180.0, le=180.0, allow_inf_nan=False),
    sort_by: str = Query(default="id", pattern="^(id|rating|price_band|name)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedRestaurants:
    stmt = select(Restaurant)

    if query and query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            Restaurant.name.ilike(pattern) | Restaurant.cuisine.ilike(pattern)
        )
    if city:
        stmt = stmt.where(Restaurant.city.ilike(city))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(cuisine))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if price_band is not None:
        stmt = stmt.where(Restaurant.price_band == price_band)
    if veg_available is True:
        veg_rest_ids = select(Dish.restaurant_id).where(Dish.veg_type == "veg").distinct()
        stmt = stmt.where(Restaurant.id.in_(veg_rest_ids))

    sort_col = getattr(Restaurant, sort_by)
    stmt = stmt.order_by(sort_col.desc() if sort_order == "desc" else sort_col.asc())

    restaurants = list(db.scalars(stmt).all())
    prep_map: dict[str, int] = {}
    if restaurants:
        rids = [r.id for r in restaurants]
        prep_rows = db.execute(
            select(Dish.restaurant_id, func.avg(Dish.prep_minutes))
            .where(Dish.restaurant_id.in_(rids))
            .group_by(Dish.restaurant_id)
        ).all()
        for rid, avg_p in prep_rows:
            if avg_p is not None:
                prep_map[rid] = max(1, int(round(float(avg_p))))

    enriched: list[RestaurantOut] = []
    for rest in restaurants:
        effective_open = is_restaurant_effectively_open(
            rest.is_open,
            rest.open_hours,
            enforce_open_hours=settings.enforce_open_hours,
        )
        if is_open is not None and effective_open != is_open:
            continue
        eta = calculate_delivery_eta(
            prep_minutes=prep_map.get(rest.id),
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=user_lat,
            user_lng=user_lng,
        )
        if max_eta_minutes is not None and eta.estimated_delivery_minutes > max_eta_minutes:
            continue
        out = RestaurantOut.model_validate(rest)
        out.is_open = effective_open
        out.delivery_estimate = DeliveryEstimateOut(
            prep_minutes=eta.prep_minutes,
            estimated_travel_minutes=eta.estimated_travel_minutes,
            estimated_delivery_minutes=eta.estimated_delivery_minutes,
            distance_km=eta.distance_km,
            is_estimate=eta.is_estimate,
            estimation_method=eta.estimation_method,
        )
        enriched.append(out)

    total = len(enriched)
    return PaginatedRestaurants(
        total=total,
        limit=limit,
        offset=offset,
        items=enriched[offset : offset + limit],
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    user_lat: float | None = Query(default=None, ge=-90.0, le=90.0, allow_inf_nan=False),
    user_lng: float | None = Query(default=None, ge=-180.0, le=180.0, allow_inf_nan=False),
    db: Session = Depends(get_db),
) -> RestaurantOut:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant {restaurant_id!r} not found",
        )
    eta = calculate_delivery_eta(
        prep_minutes=get_restaurant_prep_minutes(db, restaurant.id),
        rest_lat=restaurant.lat,
        rest_lng=restaurant.lng,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    out = RestaurantOut.model_validate(restaurant)
    out.is_open = is_restaurant_effectively_open(
        restaurant.is_open,
        restaurant.open_hours,
        enforce_open_hours=settings.enforce_open_hours,
    )
    out.delivery_estimate = DeliveryEstimateOut(
        prep_minutes=eta.prep_minutes,
        estimated_travel_minutes=eta.estimated_travel_minutes,
        estimated_delivery_minutes=eta.estimated_delivery_minutes,
        distance_km=eta.distance_km,
        is_estimate=eta.is_estimate,
        estimation_method=eta.estimation_method,
    )
    return out


@router.get("/restaurants/{restaurant_id}/menu", response_model=PaginatedDishes)
def get_restaurant_menu(
    restaurant_id: str,
    veg_type: str | None = Query(default=None),
    jain_friendly: bool | None = Query(default=None),
    min_price_paise: int | None = Query(default=None, ge=0),
    max_price_paise: int | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedDishes:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant {restaurant_id!r} not found",
        )

    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id)
    count_stmt = select(func.count()).select_from(Dish).where(Dish.restaurant_id == restaurant_id)

    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type)
        count_stmt = count_stmt.where(Dish.veg_type == veg_type)
    if jain_friendly is not None:
        stmt = stmt.where(Dish.jain_friendly == jain_friendly)
        count_stmt = count_stmt.where(Dish.jain_friendly == jain_friendly)
    if min_price_paise is not None:
        stmt = stmt.where(Dish.price_paise >= min_price_paise)
        count_stmt = count_stmt.where(Dish.price_paise >= min_price_paise)
    if max_price_paise is not None:
        stmt = stmt.where(Dish.price_paise <= max_price_paise)
        count_stmt = count_stmt.where(Dish.price_paise <= max_price_paise)
    if min_rating is not None:
        stmt = stmt.where(Dish.rating >= min_rating)
        count_stmt = count_stmt.where(Dish.rating >= min_rating)

    total = db.scalar(count_stmt) or 0
    items = list(db.scalars(stmt.order_by(Dish.id).offset(offset).limit(limit)).all())
    return PaginatedDishes(
        total=total,
        limit=limit,
        offset=offset,
        items=[DishOut.model_validate(item) for item in items],
    )


@router.get("/dishes", response_model=PaginatedDishes)
def list_dishes(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    veg_type: str | None = Query(default=None),
    jain_friendly: bool | None = Query(default=None),
    min_price_paise: int | None = Query(default=None, ge=0),
    max_price_paise: int | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedDishes:
    stmt = select(Dish)
    count_stmt = select(func.count()).select_from(Dish)

    if city or cuisine:
        stmt = stmt.join(Restaurant, Dish.restaurant_id == Restaurant.id)
        count_stmt = count_stmt.join(Restaurant, Dish.restaurant_id == Restaurant.id)
        if city:
            stmt = stmt.where(Restaurant.city.ilike(city))
            count_stmt = count_stmt.where(Restaurant.city.ilike(city))
        if cuisine:
            stmt = stmt.where(Restaurant.cuisine.ilike(cuisine))
            count_stmt = count_stmt.where(Restaurant.cuisine.ilike(cuisine))

    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type)
        count_stmt = count_stmt.where(Dish.veg_type == veg_type)
    if jain_friendly is not None:
        stmt = stmt.where(Dish.jain_friendly == jain_friendly)
        count_stmt = count_stmt.where(Dish.jain_friendly == jain_friendly)
    if min_price_paise is not None:
        stmt = stmt.where(Dish.price_paise >= min_price_paise)
        count_stmt = count_stmt.where(Dish.price_paise >= min_price_paise)
    if max_price_paise is not None:
        stmt = stmt.where(Dish.price_paise <= max_price_paise)
        count_stmt = count_stmt.where(Dish.price_paise <= max_price_paise)
    if min_rating is not None:
        stmt = stmt.where(Dish.rating >= min_rating)
        count_stmt = count_stmt.where(Dish.rating >= min_rating)

    total = db.scalar(count_stmt) or 0
    items = list(db.scalars(stmt.order_by(Dish.id).offset(offset).limit(limit)).all())
    return PaginatedDishes(
        total=total,
        limit=limit,
        offset=offset,
        items=[DishOut.model_validate(item) for item in items],
    )
