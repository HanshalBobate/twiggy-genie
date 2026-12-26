import math
from dataclasses import dataclass


EARTH_RADIUS_KM = 6371.0
AVERAGE_DELIVERY_SPEED_KMH = 25.0
PICKUP_HANDOFF_BUFFER_MINUTES = 5
FALLBACK_TRAVEL_MINUTES = 15
DEFAULT_PREP_MINUTES = 15


@dataclass(frozen=True)
class DeliveryEstimate:
    prep_minutes: int
    estimated_travel_minutes: int
    estimated_delivery_minutes: int
    distance_km: float | None
    is_estimate: bool
    estimation_method: str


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
