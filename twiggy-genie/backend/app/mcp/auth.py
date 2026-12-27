from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import hmac
import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.auth.security import hash_token
from app.config import settings
from app.database import SessionLocal
from app.models.user import AuthToken, User

_VALID_TRACE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _expected_internal_agent_marker() -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        b"twiggy-internal-mcp-agent-v1",
        hashlib.sha256,
    ).hexdigest()


def _sanitize_correlation_trace_id(raw: str) -> str | None:
    candidate = raw.strip()
    if not candidate or not _VALID_TRACE_ID_RE.fullmatch(candidate):
        return None
    return candidate

logger = logging.getLogger(__name__)

current_user_id_ctx: ContextVar[int | None] = ContextVar("current_user_id_ctx", default=None)
current_mcp_source_ctx: ContextVar[str] = ContextVar("current_mcp_source_ctx", default="external_mcp")
current_trace_id_ctx: ContextVar[str | None] = ContextVar("current_trace_id_ctx", default=None)


def _record_mcp_auth_failure(reason: str, path: str) -> None:
    """Fail-safe recording of unauthorized MCP requests without storing secrets or raw headers."""
    try:
        from app.observability.collector import TraceCollector

        with SessionLocal() as db:
            tracer = TraceCollector(
                db=db,
                session_id="mcp:auth",
                user_id=0,
                model="external-mcp",
            )
            tracer.user_ref = "anonymous"
            tracer.start()
            tracer.record(
                event_type="auth_failed",
                status="blocked",
                tool_name=None,
                duration_ms=0,
                metadata={"source": "external_mcp", "reason": reason, "path": path},
            )
            tracer.finish(status="blocked", total_duration_ms=0, guardrail_block_count=1)
    except Exception:
        logger.debug("MCP auth failure trace skipped (non-fatal)")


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
        path = str(scope.get("path", "/mcp"))
        if not auth_header.lower().startswith("bearer "):
            _record_mcp_auth_failure("missing_bearer_header", path)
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
            _record_mcp_auth_failure("invalid_or_expired_token", path)
            resp = JSONResponse(
                {"detail": "Invalid or expired bearer token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        raw_trace_id = headers.get(b"x-trace-id", b"").decode("latin-1")
        ext_trace_id = _sanitize_correlation_trace_id(raw_trace_id)
        internal_hdr = headers.get(b"x-internal-agent-token", b"").decode("latin-1").strip()
        is_trusted_internal = bool(internal_hdr) and hmac.compare_digest(
            internal_hdr, _expected_internal_agent_marker()
        )
        # Never trust a public X-Trace-Id header as proof of internal origin.
        source = "internal_agent" if is_trusted_internal else "external_mcp"

        token_ctx = current_user_id_ctx.set(user.id)
        source_ctx = current_mcp_source_ctx.set(source)
        trace_ctx = current_trace_id_ctx.set(ext_trace_id)
        try:
            await self.app(scope, receive, send)
        finally:
            current_user_id_ctx.reset(token_ctx)
            current_mcp_source_ctx.reset(source_ctx)
            current_trace_id_ctx.reset(trace_ctx)
