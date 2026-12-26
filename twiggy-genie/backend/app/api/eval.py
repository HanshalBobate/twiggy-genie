import secrets
import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password
from app.config import settings
from app.database import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/api/eval", tags=["eval"])

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_eval_rate_limit(client_ip: str) -> None:
    limit = max(1, settings.eval_token_rate_limit_per_minute)
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[client_ip]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded for /api/eval/token. Please retry shortly.",
            )
        bucket.append(now)


@router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(
    payload: EvalTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    _check_eval_rate_limit(client_ip)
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
