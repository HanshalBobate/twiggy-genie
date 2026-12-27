import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session


EARTH_RADIUS_KM = 6371.0
AVERAGE_DELIVERY_SPEED_KMH = 25.0
PICKUP_HANDOFF_BUFFER_MINUTES = 5
FALLBACK_TRAVEL_MINUTES = 15
DEFAULT_PREP_MINUTES = 15

try:
    IST_TZ = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")

# Test-only injectable clock hook (defaults to real UTC wall clock in production)
_CLOCK_FN: Callable[[], datetime] | None = None


def set_clock_for_tests(fn: Callable[[], datetime] | None) -> None:
    global _CLOCK_FN
    _CLOCK_FN = fn


def get_current_utc() -> datetime:
    if _CLOCK_FN is not None:
        dt = _CLOCK_FN()
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def is_within_open_hours(open_hours: str | None, now_utc: datetime | None = None) -> bool:
    """Evaluate HH:MM-HH:MM opening interval in Asia/Kolkata (supports overnight like 18:00-02:00).

    - Missing/blank open_hours defers to Restaurant.is_open (returns True).
    - Malformed strings or invalid hours/minutes fail CLOSED (returns False).
    """
    if open_hours is None or not open_hours.strip():
        return True
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", open_hours)
    if not m:
        return False
    sh, sm, eh, em = (int(m.group(i)) for i in range(1, 5))
    if not (0 <= sh <= 23 and 0 <= eh <= 23 and 0 <= sm <= 59 and 0 <= em <= 59):
        return False
    start_min = sh * 60 + sm
    end_min = eh * 60 + em
    ref = now_utc if now_utc is not None else get_current_utc()
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    local_dt = ref.astimezone(IST_TZ)
    cur_min = local_dt.hour * 60 + local_dt.minute
    if start_min == end_min:
        return True
    if start_min < end_min:
        return start_min <= cur_min < end_min
    # Overnight window (e.g., 18:00-02:00)
    return cur_min >= start_min or cur_min < end_min


def is_restaurant_effectively_open(
    is_open_flag: bool | None,
    open_hours: str | None,
    enforce_open_hours: bool = True,
    now_utc: datetime | None = None,
) -> bool:
    """Single source of truth for restaurant availability across REST and MCP."""
    if not bool(is_open_flag):
        return False
    if not enforce_open_hours:
        return True
    return is_within_open_hours(open_hours, now_utc=now_utc)


def get_restaurant_prep_minutes(db: Session, restaurant_id: str) -> int:
    from app.models.restaurant import Dish

    avg_prep = db.scalar(
        select(func.avg(Dish.prep_minutes)).where(Dish.restaurant_id == restaurant_id)
    )
    if avg_prep is None:
        return DEFAULT_PREP_MINUTES
    return max(1, int(round(float(avg_prep))))


@dataclass(frozen=True)
class DeliveryEstimate:
    prep_minutes: int
    estimated_travel_minutes: int
    estimated_delivery_minutes: int
    distance_km: float | None
    is_estimate: bool
    estimation_method: str


def validate_lat_lng(lat: float | None, lng: float | None) -> None:
    """Validate optional WGS84 coordinates (finite, lat in [-90, 90], lng in [-180, 180])."""
    if lat is not None:
        if isinstance(lat, bool) or not math.isfinite(lat) or not (-90.0 <= lat <= 90.0):
            raise ValueError(f"Invalid latitude {lat!r}: must be a finite number between -90 and 90.")
    if lng is not None:
        if isinstance(lng, bool) or not math.isfinite(lng) or not (-180.0 <= lng <= 180.0):
            raise ValueError(f"Invalid longitude {lng!r}: must be a finite number between -180 and 180.")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    lat1_rad, lng1_rad = math.radians(lat1), math.radians(lng1)
    lat2_rad, lng2_rad = math.radians(lat2), math.radians(lng2)
    dlat = lat2_rad - lat1_rad
    dlng = lng2_rad - lng1_rad
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_KM * c


def calculate_delivery_eta(
    prep_minutes: int | None,
    rest_lat: float | None,
    rest_lng: float | None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> DeliveryEstimate:
    prep = prep_minutes if prep_minutes is not None else DEFAULT_PREP_MINUTES

    if (
        rest_lat is not None
        and rest_lng is not None
        and user_lat is not None
        and user_lng is not None
    ):
        distance_km = round(haversine_km(rest_lat, rest_lng, user_lat, user_lng), 2)
        travel_minutes = max(
            1,
            math.ceil((distance_km / AVERAGE_DELIVERY_SPEED_KMH) * 60)
            + PICKUP_HANDOFF_BUFFER_MINUTES,
        )
        return DeliveryEstimate(
            prep_minutes=prep,
            estimated_travel_minutes=travel_minutes,
            estimated_delivery_minutes=prep + travel_minutes,
            distance_km=distance_km,
            is_estimate=True,
            estimation_method="haversine_distance_estimate",
        )

    return DeliveryEstimate(
        prep_minutes=prep,
        estimated_travel_minutes=FALLBACK_TRAVEL_MINUTES,
        estimated_delivery_minutes=prep + FALLBACK_TRAVEL_MINUTES,
        distance_km=None,
        is_estimate=True,
        estimation_method="deterministic_fallback_estimate",
    )
