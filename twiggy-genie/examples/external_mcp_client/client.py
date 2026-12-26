"""Standalone external MCP Streamable HTTP client for Twiggy Genie.

Intentionally has ZERO imports from the Twiggy Genie backend, FastAPI,
SQLAlchemy, or SQLite. Communicates strictly over remote HTTP /mcp.
"""
from __future__ import annotations

import json
import os
from typing import Any

import httpx


class ExternalMCPError(RuntimeError):
    pass


class TwiggyExternalMCPClient:
    def __init__(
        self,
        server_url: str | None = None,
        bearer_token: str | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.server_url = (server_url or os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")).rstrip("/")
        self.bearer_token = bearer_token or os.getenv("TWIGGY_TOKEN", "")
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout, follow_redirects=False)
        self._session_id: str | None = None
        self._req_id = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        resp = self._client.post(self.server_url, json=payload, headers=self._headers())
        if resp.status_code == 401:
            raise ExternalMCPError("HTTP 401: Missing, invalid, or expired Bearer token.")
        if resp.status_code in (301, 302, 307, 308):
            raise ExternalMCPError(f"Unexpected redirect ({resp.status_code}) on {self.server_url}")
        if resp.status_code >= 400:
            raise ExternalMCPError(f"HTTP {resp.status_code}: {resp.text[:200]}")
        return resp

    def initialize(self) -> dict[str, Any]:
        resp = self._post(
            {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "twiggy-external-client", "version": "1.0.0"},
                },
            }
        )
        self._session_id = resp.headers.get("mcp-session-id")
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return resp.json()

    def list_tools(self) -> list[dict[str, Any]]:
        if not self._session_id:
            self.initialize()
        resp = self._post({"jsonrpc": "2.0", "id": self._next_id(), "method": "tools/list"})
        return resp.json().get("result", {}).get("tools", [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self._session_id:
            self.initialize()
        resp = self._post(
            {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            }
        )
        data = resp.json()
        if "error" in data:
            return {"error": data["error"].get("message", "JSON-RPC error")}
        content = data.get("result", {}).get("content", [])
        if not content:
            return {}
        text = content[0].get("text", "{}")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}

    def close(self) -> None:
        if self._session_id:
            try:
                self._client.delete(self.server_url, headers=self._headers())
            except Exception:
                pass
            self._session_id = None
        self._client.close()

    def __enter__(self) -> TwiggyExternalMCPClient:
        self.initialize()
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()
