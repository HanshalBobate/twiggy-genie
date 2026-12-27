"""Time-of-day (IST) & optional live weather-aware contextual recommendations.

Uses the free, keyless Open-Meteo API with a short timeout and 15-minute cache;
gracefully falls back to IST time-of-day suggestions if weather is unreachable.
All returned dishes are strictly filtered by the user's server-side guardrails.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.guardrails.validators import validate_allergens, validate_diet
from app.models.restaurant import Dish, Restaurant
from app.models.user import User
from app.services.delivery import is_within_open_hours

IST = timezone(timedelta(hours=5, minutes=30))

# Approximate city centroids for optional Open-Meteo lookup
CITY_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "pune": (18.5204, 73.8567),
    "chennai": (13.0827, 80.2707),
    "kolkata": (22.5726, 88.3639),
    "nagpur": (21.1458, 79.0882),
    "jaipur": (26.9124, 75.7873),
    "ahmedabad": (23.0225, 72.5714),
}

_WEATHER_CACHE_LOCK = threading.Lock()
_WEATHER_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_WEATHER_TTL_SECONDS = 900.0


def resolve_meal_slot(now_utc: datetime | None = None) -> dict[str, Any]:
    now_ist = (now_utc or datetime.now(timezone.utc)).astimezone(IST)
    hour = now_ist.hour
    if 5 <= hour < 11:
        return {
            "slot": "breakfast",
            "label": "Breakfast",
            "reason": "Morning favourites — crisp, light, and energising.",
            "keywords": ["dosa", "idli", "poha", "upma", "paratha", "uttapam", "chai", "coffee"],
            "max_spice": 2,
            "prompt": "Suggest a light breakfast under ₹250",
        }
    if 11 <= hour < 16:
        return {
            "slot": "lunch",
            "label": "Lunch",
            "reason": "Hearty midday bowls, thalis, and biryanis.",
            "keywords": ["thali", "biryani", "bowl", "rice", "curry", "dal", "roti", "pulao"],
            "max_spice": 4,
            "prompt": "Find a filling lunch under ₹350",
        }
    if 16 <= hour < 19:
        return {
            "slot": "snacks",
            "label": "Evening Snacks",
            "reason": "Crisp chaat, samosas, and tea-time bites.",
            "keywords": ["chaat", "samosa", "pakora", "vada", "roll", "bhel", "tikki", "sandwich"],
            "max_spice": 4,
            "prompt": "Evening chaat or snacks under ₹200",
        }
    if 19 <= hour < 23:
        return {
            "slot": "dinner",
            "label": "Dinner",
            "reason": "Comforting curries, charred breads, and evening specials.",
            "keywords": ["paneer", "masala", "naan", "biryani", "dal", "korma", "tikka", "noodles"],
            "max_spice": 4,
            "prompt": "Comforting dinner under ₹400",
        }
    return {
        "slot": "late_night",
        "label": "Late-Night Cravings",
        "reason": "Quick bites from kitchens open late.",
        "keywords": ["roll", "maggi", "biryani", "burger", "paratha", "dosa", "noodles", "momos"],
        "max_spice": 4,
        "prompt": "Quick late-night food that is open now",
    }


def _describe_weather_code(code: int, temp_c: float) -> tuple[str, str, list[str]]:
    # Open-Meteo WMO weather interpretation codes
    if code in {51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99}:
        return (
            "rainy",
            "Rainy outside — warm, crispy, comforting bites pair best.",
            ["pakora", "samosa", "chaat", "soup", "masala", "noodles", "chai"],
        )
    if temp_c >= 32.0:
        return (
            "hot",
            f"Warm {temp_c:.0f}°C outside — lighter, refreshing picks.",
            ["salad", "raita", "lassi", "idli", "curd", "chaat", "bowl"],
        )
    if temp_c <= 20.0:
        return (
            "cool",
            f"Cool {temp_c:.0f}°C weather — hot, spiced comfort dishes hit the spot.",
            ["biryani", "curry", "soup", "masala", "naan", "paratha", "dal"],
        )
    return (
        "pleasant",
        f"Pleasant {temp_c:.0f}°C weather — great for any craving.",
        [],
    )


def fetch_weather_for_location(
    city: str | None,
    lat: float | None,
    lng: float | None,
) -> dict[str, Any]:
    resolved_lat, resolved_lng = lat, lng
    if (resolved_lat is None or resolved_lng is None) and city:
        coords = CITY_COORDS.get(city.strip().lower())
        if coords:
            resolved_lat, resolved_lng = coords

    if resolved_lat is None or resolved_lng is None:
        return {"available": False, "source": "none", "condition": None, "temperature_c": None, "mood_note": None, "keywords": []}

    cache_key = f"{resolved_lat:.2f},{resolved_lng:.2f}"
    now = time.monotonic()
    with _WEATHER_CACHE_LOCK:
        cached = _WEATHER_CACHE.get(cache_key)
        if cached and now - cached[0] < _WEATHER_TTL_SECONDS:
            return cached[1]

    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": round(resolved_lat, 4),
                "longitude": round(resolved_lng, 4),
                "current": "temperature_2m,weather_code",
            },
            timeout=2.5,
        )
        resp.raise_for_status()
        current = resp.json().get("current") or {}
        temp_c = float(current["temperature_2m"])
        wmo = int(current["weather_code"])
        condition, mood_note, kw = _describe_weather_code(wmo, temp_c)
        result = {
            "available": True,
            "source": "open-meteo-live",
            "condition": condition,
            "temperature_c": round(temp_c, 1),
            "weather_code": wmo,
            "mood_note": mood_note,
            "keywords": kw,
        }
        with _WEATHER_CACHE_LOCK:
            _WEATHER_CACHE[cache_key] = (now, result)
        return result
    except Exception:
        return {
            "available": False,
            "source": "unavailable",
            "condition": None,
            "temperature_c": None,
            "mood_note": None,
            "keywords": [],
        }


def build_contextual_suggestions(
    db: Session,
    user: User,
    *,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    limit: int = 6,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    profile = user.profile
    effective_city = city or (profile.city if profile else None)
    effective_lat = lat if lat is not None else (profile.lat if profile else None)
    effective_lng = lng if lng is not None else (profile.lng if profile else None)
    diet = profile.diet if profile else "nonveg"
    allergens = (profile.allergens or []) if profile else []
    budget_paise = profile.budget_paise if profile else None

    meal = resolve_meal_slot(now_utc)
    weather = fetch_weather_for_location(effective_city, effective_lat, effective_lng)
    target_keywords = list(dict.fromkeys(weather["keywords"] + meal["keywords"]))

    rest_stmt = select(Restaurant)
    if effective_city:
        rest_stmt = rest_stmt.where(Restaurant.city.ilike(effective_city.strip()))
    rests = db.scalars(rest_stmt).all()
    city_matched = bool(rests) if effective_city else True
    # Only fall back to all cities when user has no city configured
    if not rests and not effective_city:
        rests = db.scalars(select(Restaurant)).all()

    open_rests = {r.id: r for r in rests if r.is_open and is_within_open_hours(r.open_hours)}
    if not open_rests:
        open_rests = {r.id: r for r in rests}

    dishes = (
        db.scalars(select(Dish).where(Dish.restaurant_id.in_(list(open_rests.keys())))).all()
        if open_rests
        else []
    )

    scored: list[tuple[float, Dish, Restaurant, str]] = []
    for dish in dishes:
        if budget_paise is not None and dish.price_paise + 4000 > budget_paise:
            continue
        try:
            validate_diet(diet, dish)
            validate_allergens(allergens, dish)
        except HTTPException:
            continue

        rest = open_rests[dish.restaurant_id]
        name_low = dish.name.lower()
        score = float(rest.rating or 4.0)
        matched_reason = meal["label"]
        for kw in weather["keywords"]:
            if kw in name_low:
                score += 2.2
                matched_reason = f"{weather['condition'].title()} weather pick"
                break
        for kw in meal["keywords"]:
            if kw in name_low:
                score += 1.6
                if matched_reason == meal["label"]:
                    matched_reason = f"{meal['label']} pick"
                break
        if dish.spice_level <= meal["max_spice"]:
            score += 0.4
        scored.append((score, dish, rest, matched_reason))

    scored.sort(key=lambda t: (-t[0], t[1].price_paise))
    suggestions = []
    seen_names: set[str] = set()
    for _, dish, rest, reason in scored:
        key = dish.name.lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        suggestions.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "city": rest.city,
                "price_paise": dish.price_paise,
                "veg_type": dish.veg_type,
                "spice_level": dish.spice_level,
                "prep_minutes": dish.prep_minutes,
                "reason": reason,
                "prompt": f"Order {dish.name} from {rest.name} in {rest.city}",
            }
        )
        if len(suggestions) >= limit:
            break

    now_ist = (now_utc or datetime.now(timezone.utc)).astimezone(IST)
    return {
        "local_time_ist": now_ist.strftime("%H:%M IST"),
        "city": effective_city,
        "city_matched": city_matched,
        "meal_slot": meal["slot"],
        "meal_label": meal["label"],
        "meal_reason": meal["reason"],
        "suggested_prompt": meal["prompt"],
        "weather": {
            "available": weather["available"],
            "source": weather["source"],
            "condition": weather["condition"],
            "temperature_c": weather["temperature_c"],
            "mood_note": weather["mood_note"],
        },
        "keywords_used": target_keywords[:8],
        "suggestions": suggestions,
    }
