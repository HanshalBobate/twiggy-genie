import secrets
import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password
from app.database import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)) -> EvalTokenResponse:
    unique_id = uuid.uuid4().hex
    email = f"eval-{unique_id}@twiggy-genie.local"
    random_password = secrets.token_urlsafe(32)

    user = User(
        email=email,
        password_hash=hash_password(random_password),
        full_name=f"Eval User {unique_id[:8]}",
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
        budget_paise=budget_paise,
    )
    db.add(profile)
    db.commit()

    token = create_access_token(db, user.id)
    return EvalTokenResponse(token=token)
