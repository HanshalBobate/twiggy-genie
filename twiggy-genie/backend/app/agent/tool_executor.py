import hashlib
import hmac
import json
from typing import Any

import httpx

from app.config import settings


def compute_internal_agent_marker() -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        b"twiggy-internal-mcp-agent-v1",
        hashlib.sha256,
    ).hexdigest()


class MCPClientError(Exception):
    pass


class MCPToolExecutor:
    """Async Streamable HTTP MCP client that reuses one HTTP client and forwards the user's Bearer token."""

    def __init__(
        self,
        bearer_token: str,
        server_url: str | None = None,
        http_client: httpx.AsyncClient | None = None,
        trace_id: str | None = None,
    ) -> None:
        self.bearer_token = bearer_token
        self.server_url = server_url or settings.mcp_server_url
        self._external_client = http_client
        self._owned_client: httpx.AsyncClient | None = None
        self._session_id: str | None = None
        self.trace_id: str | None = trace_id
        self.mcp_calls_count: int = 0

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.bearer_token}",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        if self.trace_id:
            headers["X-Trace-Id"] = self.trace_id
            headers["X-Internal-Agent-Token"] = compute_internal_agent_marker()
        return headers

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._external_client is not None:
            return self._external_client
        if self._owned_client is None:
            self._owned_client = httpx.AsyncClient(
                timeout=settings.groq_timeout_seconds,
                follow_redirects=False,
            )
        return self._owned_client

    async def _post(self, payload: dict[str, Any]) -> httpx.Response:
        client = self._ensure_client()
        resp = await client.post(
            self.server_url,
            json=payload,
            headers=self._headers(),
        )
        if resp.status_code == 401:
            raise MCPClientError("MCP authentication failed (401).")
        if resp.status_code >= 300:
            raise MCPClientError(f"MCP server error ({resp.status_code}).")
        return resp

    async def initialize(self) -> None:
        if self._session_id is not None:
            return
        resp = await self._post(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "twiggy-genie-agent", "version": "1.0.0"},
                },
            }
        )
        self._session_id = resp.headers.get("mcp-session-id")
        await self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    async def list_tools_for_groq(self) -> list[dict[str, Any]]:
        await self.initialize()
        resp = await self._post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        data = resp.json()
        tools = data.get("result", {}).get("tools", [])
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("inputSchema", {"type": "object", "properties": {}}),
                },
            }
            for t in tools
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any], req_id: int = 3) -> dict[str, Any]:
        await self.initialize()
        self.mcp_calls_count += 1
        resp = await self._post(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        data = resp.json()
        if "error" in data:
            return {
                "error": data["error"].get("message", "MCP tool error"),
                "mcp_is_error": True,
            }
        result_obj = data.get("result", {})
        is_error = bool(result_obj.get("isError", False))
        content = result_obj.get("content", [])
        if not content:
            return {"error": "MCP tool returned an error with no details.", "mcp_is_error": True} if is_error else {}
        text = content[0].get("text", "{}")
        try:
            parsed = json.loads(text)
            if is_error:
                if isinstance(parsed, dict) and "error" in parsed:
                    return {**parsed, "mcp_is_error": True}
                return {"error": str(parsed), "mcp_is_error": True}
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except json.JSONDecodeError:
            if is_error:
                return {"error": text.strip() or "MCP tool returned an error.", "mcp_is_error": True}
            return {"raw": text}

    async def close(self) -> None:
        if self._session_id and (self._external_client is not None or self._owned_client is not None):
            client = self._external_client or self._owned_client
            try:
                await client.delete(self.server_url, headers=self._headers())
            except Exception:
                pass
            self._session_id = None
        if self._owned_client is not None:
            await self._owned_client.aclose()
            self._owned_client = None
