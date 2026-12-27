import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from mcp.server.transport_security import TransportSecuritySettings

from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.chat import router as chat_router
from app.api.commerce import router as commerce_router
from app.api.eval import router as eval_router
from app.api.group_orders import router as group_orders_router
from app.api.orders import router as orders_router
from app.api.stats import router as stats_router
from app.api.voice import router as voice_router
from app.config import settings
from app.database import init_db
from app.mcp.auth import MCPAuthMiddleware
from app.mcp.server import mcp_server
from app.logistics.router import router as operations_router
from app.observability.router import router as observability_router
from app.recommendations.router import router as recommendations_router

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Twiggy Genie — Foundation, Commerce Engine & Remote MCP Server",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(commerce_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(group_orders_router)
app.include_router(stats_router)
app.include_router(voice_router)
app.include_router(chat_router)
app.include_router(observability_router)
app.include_router(operations_router)
app.include_router(recommendations_router)

_mcp_app = mcp_server.streamable_http_app(
    streamable_http_path="/",
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
app.mount("/mcp", MCPAuthMiddleware(_mcp_app))


class _MCPExactPathMiddleware:
    """Serve /mcp directly without a 307 redirect to /mcp/."""

    def __init__(self, asgi_app: ASGIApp) -> None:
        self.asgi_app = asgi_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path") == "/mcp":
            scope = dict(scope)
            scope["path"] = "/mcp/"
            raw = scope.get("raw_path")
            if raw == b"/mcp":
                scope["raw_path"] = b"/mcp/"
        await self.asgi_app(scope, receive, send)


app.add_middleware(_MCPExactPathMiddleware)
