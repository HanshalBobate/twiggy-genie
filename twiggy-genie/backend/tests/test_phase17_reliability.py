"""Phase 17 reliability tests: Groq tool_use_failed recovery, malformed JSON, exhaustion & mutation safety."""
from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest
from groq import BadRequestError

import app.agent.tool_executor as te_mod
from app.agent.orchestrator import GenieOrchestrator
from app.api.chat import get_orchestrator
from app.main import app as fastapi_app
from app.models.restaurant import Dish, Restaurant


def _make_tool_use_failed_error() -> BadRequestError:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(
        400,
        request=req,
        json={
            "error": {
                "message": "Failed to parse tool call arguments as JSON",
                "type": "invalid_request_error",
                "code": "tool_use_failed",
                "failed_generation": '{"name":"search_restaurants","arguments":{"city":"Delhi","limit":10"}}',
            }
        },
    )
    return BadRequestError("tool_use_failed: Failed to parse tool call arguments as JSON", response=resp, body=resp.json())


def test_p17_tool_use_failed_recovers_on_retry(client, monkeypatch: pytest.MonkeyPatch):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    attempts = {"n": 0}

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _mock_call(self, name: str, args: dict, req_id: int = 3):
        return {"restaurants": [{"id": "R003", "name": "Delhi Spice", "is_open": True}], "count": 1}

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    monkeypatch.setattr(te_mod.MCPToolExecutor, "call_tool", _mock_call)

    async def _flaky_create(**kwargs):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise _make_tool_use_failed_error()
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Recovered cleanly.", tool_calls=[]))],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10),
        )

    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_flaky_create)))
    )
    try:
        r = client.post("/api/chat", json={"message": "jain food, gluten free"}, headers=h)
        assert r.status_code == 200
        assert attempts["n"] == 2
        assert "Recovered cleanly." in r.json()["reply"]
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)


def test_p17_tool_use_failed_exhaustion_preserves_cart_and_returns_helpful_msg(client, db_session, monkeypatch: pytest.MonkeyPatch):
    db_session.add_all([
        Restaurant(id="R001", name="Open", city="Delhi", cuisine="North", rating=4.5, is_open=True, open_hours="10:00-23:00", price_band=2, lat=28.6, lng=77.2),
        Dish(id="D0001", restaurant_id="R001", name="Dal", veg_type="veg", jain_friendly=True, allergens=[], price_paise=15000, prep_minutes=15),
    ])
    db_session.commit()
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1}).status_code == 200

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _always_fail(**_kwargs):
        raise _make_tool_use_failed_error()

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_always_fail)))
    )
    try:
        r = client.post("/api/chat", json={"message": "find food"}, headers=h)
        assert r.status_code == 200
        assert "malformed tool call" in r.json()["reply"].lower()
        assert "not modified" in r.json()["reply"].lower()
        # Cart MUST remain intact!
        cart = client.get("/api/cart", headers=h).json()
        assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 1
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)


def test_p17_malformed_json_tool_args_never_executed(client, monkeypatch: pytest.MonkeyPatch):
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    executed = {"count": 0}

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "add_to_cart", "parameters": {}}}]

    async def _mock_call(self, name: str, args: dict, req_id: int = 3):
        executed["count"] += 1
        return {"ok": True}

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    monkeypatch.setattr(te_mod.MCPToolExecutor, "call_tool", _mock_call)

    items = [
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[SimpleNamespace(id="b1", function=SimpleNamespace(name="add_to_cart", arguments='{"dish_id":"D0001","quantity":1"'))]))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        ),
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Could not run malformed tool call.", tool_calls=[]))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        ),
    ]

    async def _scripted(**_kwargs):
        return items.pop(0)

    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_scripted)))
    )
    try:
        r = client.post("/api/chat", json={"message": "add dosa"}, headers=h)
        assert r.status_code == 200
        assert executed["count"] == 0
        assert r.json()["tool_traces"][0]["status"] == "Error"
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)


def test_p17_long_retry_after_fails_fast(client, monkeypatch: pytest.MonkeyPatch):
    from groq import RateLimitError

    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    calls = {"n": 0}

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _tpd_429(**_kwargs):
        calls["n"] += 1
        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        resp = httpx.Response(429, request=req, headers={"retry-after": "864"}, json={"error": {"message": "TPD limit"}})
        raise RateLimitError("TPD limit", response=resp, body={"error": {"message": "TPD limit"}})

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_tpd_429)))
    )
    try:
        r = client.post("/api/chat", json={"message": "find food"}, headers=h)
        assert r.status_code == 200
        # Must NOT sleep 864s or retry when Retry-After > 10s!
        assert calls["n"] == 1
        assert "rate-limited" in r.json()["reply"].lower()
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)
