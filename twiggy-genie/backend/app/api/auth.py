from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.security import create_access_token, hash_password, verify_password
from app.database import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import LoginRequest, ProfileUpdateRequest, SignupRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    budget_paise = payload.budget * 100 if payload.budget is not None else None
    profile = UserProfile(
        user_id=user.id,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        address=payload.address,
        lat=payload.lat,
        lng=payload.lng,
        budget_paise=budget_paise,
    )
    db.add(profile)
    db.commit()

    token = create_access_token(db, user.id)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    token = create_access_token(db, user.id)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


_MCP_TOOL_CATALOG = [
    {
        "name": "search_restaurants",
        "description": "Search open restaurants filtered by city, cuisine, query, rating, price band, ETA, and vegetarian availability.",
        "inputs": ["city?", "cuisine?", "query?", "veg_only?", "min_rating?", "max_eta_minutes?", "limit?"],
    },
    {
        "name": "get_menu",
        "description": "Fetch full structured menu for a restaurant including veg_type, jain_friendly, spice_level, allergens, and price_paise.",
        "inputs": ["restaurant_id"],
    },
    {
        "name": "add_to_cart",
        "description": "Add a dish to the authenticated user's cart. Server enforces open hours, single-restaurant cart, diet, allergens (fail-closed), and budget.",
        "inputs": ["dish_id", "quantity?"],
    },
    {
        "name": "view_cart",
        "description": "Return the authenticated user's current cart items and server-calculated subtotal_paise.",
        "inputs": [],
    },
    {
        "name": "preview_order",
        "description": "Re-validate all dietary/allergen/budget guardrails, compute ₹40 delivery fee & simulated ETA, and issue a single-use 5-minute confirmation_id.",
        "inputs": ["user_lat?", "user_lng?"],
    },
    {
        "name": "place_order",
        "description": "Atomically create an order using a valid confirmation_id from preview_order. Requires confirm_high_value=true when total exceeds ₹2,000.",
        "inputs": ["confirmation_id", "delivery_address?", "confirm_high_value?", "idempotency_key?"],
    },
    {
        "name": "track_order",
        "description": "Retrieve the simulated lifecycle status (PLACED → DELIVERED), ETA, and timestamped status history for an owned order.",
        "inputs": ["order_id"],
    },
    {
        "name": "cancel_order",
        "description": "Cancel an eligible owned order (before dispatch/delivery) and release simulated inventory reservations.",
        "inputs": ["order_id", "reason?"],
    },
]


@router.post("/mcp-token")
def issue_persistent_mcp_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Issue a persisted 30-day Bearer token bound to the logged-in user for external MCP clients."""
    expires_days = 30
    token = create_access_token(db, current_user.id, expires_hours=expires_days * 24)
    return {
        "token": token,
        "expires_in_days": expires_days,
        "user_email": current_user.email,
        "mcp_path": "/mcp",
        "transport": "streamable-http",
        "auth_required": True,
        "tools": _MCP_TOOL_CATALOG,
    }


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    fields_set = payload.model_fields_set
    if "full_name" in fields_set:
        current_user.full_name = payload.full_name
    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()
    if "diet" in fields_set and payload.diet is not None:
        profile.diet = payload.diet
    if "allergens" in fields_set and payload.allergens is not None:
        profile.allergens = payload.allergens
    if "city" in fields_set:
        profile.city = payload.city
    if "address" in fields_set:
        profile.address = payload.address
    if "lat" in fields_set:
        profile.lat = payload.lat
    if "lng" in fields_set:
        profile.lng = payload.lng
    if "budget" in fields_set:
        profile.budget_paise = payload.budget * 100 if payload.budget is not None else None
    db.commit()
    db.refresh(current_user)
    return current_user
