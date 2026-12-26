from contextvars import ContextVar
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.auth.security import hash_token
from app.database import SessionLocal
from app.models.user import AuthToken, User

current_user_id_ctx: ContextVar[int | None] = ContextVar("current_user_id_ctx", default=None)


def resolve_user_from_token(db: Session, raw_token: str) -> User | None:
    if not raw_token:
        return None
    token_hash = hash_token(raw_token)
    auth_token = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash))
    if auth_token is None:
        return None

    expires_at = auth_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        return None

    user = db.get(User, auth_token.user_id)
    if user is None or not user.is_active:
        return None
    return user


class MCPAuthMiddleware:
    """ASGI middleware enforcing Bearer token authentication on /mcp."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode("latin-1")
        if not auth_header.lower().startswith("bearer "):
            resp = JSONResponse(
                {"detail": "Missing or invalid Authorization Bearer header"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        raw_token = auth_header[7:].strip()
        with SessionLocal() as db:
            user = resolve_user_from_token(db, raw_token)

        if user is None:
            resp = JSONResponse(
                {"detail": "Invalid or expired bearer token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        token_ctx = current_user_id_ctx.set(user.id)
        try:
            await self.app(scope, receive, send)
        finally:
            current_user_id_ctx.reset(token_ctx)
