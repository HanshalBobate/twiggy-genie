from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DeliveryEstimateOut(BaseModel):
    prep_minutes: int
    estimated_travel_minutes: int
    estimated_delivery_minutes: int
    distance_km: float | None = None
    is_estimate: bool = True
    estimation_method: str


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str | None
    lat: float | None
    lng: float | None
    rating: float | None
    open_hours: str | None
    is_open: bool
    price_band: int | None
    delivery_estimate: DeliveryEstimateOut | None = None


class DishOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int | None
    allergens: list[str]
    price_paise: int
    prep_minutes: int | None
    rating: float | None


class PaginatedRestaurants(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[RestaurantOut]


class PaginatedDishes(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[DishOut]


class CartItemAddRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=50)


class CartItemOut(BaseModel):
    id: int
    dish_id: str
    dish_name: str
    unit_price_paise: int
    quantity: int
    line_total_paise: int


class CartOut(BaseModel):
    id: int
    restaurant_id: str | None
    items: list[CartItemOut]
    subtotal_paise: int


class OrderPreviewRequest(BaseModel):
    user_lat: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    user_lng: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant: RestaurantOut
    items: list[CartItemOut]
    subtotal_paise: int
    delivery_fee_paise: int
    total_paise: int
    estimated_delivery_minutes: int
    warnings: list[str]


class OrderPlaceRequest(BaseModel):
    confirmation_id: str
    delivery_address: str | None = Field(default=None, max_length=500)
    confirm_high_value: bool = False


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dish_id: str | None
    dish_name: str
    unit_price_paise: int
    quantity: int


class OrderStatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    note: str | None
    created_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    restaurant_id: str | None
    status: str
    subtotal_paise: int
    delivery_fee_paise: int
    total_paise: int
    estimated_delivery_minutes: int | None
    delivery_address: str | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime
    items: list[OrderItemOut]


class OrderTrackOut(BaseModel):
    order: OrderOut
    restaurant: RestaurantOut | None
    status_history: list[OrderStatusHistoryOut]


class OrderCancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
