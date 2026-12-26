import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

import app.mcp.auth as mcp_auth_mod
import app.mcp.server as mcp_server_mod
from app.agent.orchestrator import GenieOrchestrator
from app.agent.safety import extract_constraints, is_explicit_confirmation
from app.api.chat import get_orchestrator
from app.main import app
from app.models.restaurant import Dish, Restaurant


class _FakeGroqCompletions:
    def __init__(self, scripted_responses: list):
        self._responses = list(scripted_responses)

    async def create(self, **_kwargs):
        if not self._responses:
            raise RuntimeError("No more scripted responses")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _FakeGroqClient:
    def __init__(self, scripted_responses: list):
        self.chat = SimpleNamespace(completions=_FakeGroqCompletions(scripted_responses))


def _make_llm_msg(content: str = "", tool_calls: list | None = None, prompt_tokens: int = 50, completion_tokens: int = 20):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls or []))],
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
    )


def _make_tool_call(tc_id: str, name: str, args: dict):
    return SimpleNamespace(
        id=tc_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(args)),
    )


def test_constraint_extraction_and_confirmation_safety() -> None:
    c = extract_constraints(
        "Order something spicy under ₹300 that arrives within 30 minutes. I'm vegetarian and allergic to peanuts."
    )
    assert c["diet"] == "veg"
    assert "peanut" in c["allergens"]
    assert c["max_budget"] == 300
    assert c["max_eta_minutes"] == 30
    assert c["spice_preference"] == "spicy"

    assert is_explicit_confirmation("Yes, place the order.") is True
    assert is_explicit_confirmation("Confirm") is True
    assert is_explicit_confirmation("Go ahead and order") is True
    assert is_explicit_confirmation("Looks good") is False
    assert is_explicit_confirmation("Maybe") is False
    assert is_explicit_confirmation("How long will it take?") is False


def test_chat_multi_turn_streaming_and_isolation(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_session.bind)
    monkeypatch.setattr(mcp_auth_mod, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(mcp_server_mod, "SessionLocal", TestingSessionLocal)

    r1 = Restaurant(
        id="R001", name="Veg Delight", city="Nagpur", cuisine="South Indian",
        rating=4.5, is_open=True, price_band=2,
    )
    d1 = Dish(
        id="D0001", restaurant_id="R001", name="Masala Dosa", veg_type="veg",
        jain_friendly=True, allergens=[], price_paise=12000, prep_minutes=10,
    )
    db_session.add_all([r1, d1])
    db_session.commit()

    tok1 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Nagpur", "budget": 500},
    ).json()["token"]
    tok2 = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Nagpur", "budget": 500},
    ).json()["token"]

    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    # Mock list_tools_for_groq & call_tool to avoid nested ASGI deadlock in sync TestClient
    import app.agent.tool_executor as te_mod

    async def _mock_list_tools(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _mock_call_tool(self, name: str, arguments: dict, req_id: int = 3):
        if name == "search_restaurants":
            return {"restaurants": [{"id": "R001", "name": "Veg Delight"}], "count": 1}
        if name == "preview_order":
            return {"confirmation_id": "conf-123", "total_paise": 16000}
        return {"ok": True}

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list_tools)
    monkeypatch.setattr(te_mod.MCPToolExecutor, "call_tool", _mock_call_tool)

    fake_groq = _FakeGroqClient([
        _make_llm_msg(tool_calls=[_make_tool_call("tc1", "search_restaurants", {"city": "Nagpur"})]),
        _make_llm_msg(content="I found Veg Delight in Nagpur!"),
        # Second turn: LLM tries to place_order on an ambiguous message -> must be blocked!
        _make_llm_msg(tool_calls=[_make_tool_call("tc2", "place_order", {"confirmation_id": "conf-123"})]),
        _make_llm_msg(content="Please confirm explicitly before I place the order."),
        # Third turn: Streaming
        _make_llm_msg(content="Here is your streamed reply."),
    ])
    orch = GenieOrchestrator(groq_client=fake_groq)
    app.dependency_overrides[get_orchestrator] = lambda: orch

    try:
        # Turn 1
        resp1 = client.post("/api/chat", json={"message": "Find veg food in Nagpur"}, headers=h1)
        assert resp1.status_code == 200
        data1 = resp1.json()
        session_id = data1["session_id"]
        assert "Veg Delight" in data1["reply"]
        assert data1["tool_traces"][0]["tool"] == "search_restaurants"
        assert data1["tool_traces"][0]["status"] == "Success"

        # Turn 2: Ambiguous confirmation blocks place_order
        resp2 = client.post(
            "/api/chat",
            json={"message": "Looks good, maybe", "session_id": session_id},
            headers=h1,
        )
        assert resp2.status_code == 200
        assert resp2.json()["tool_traces"][0]["tool"] == "place_order"
        assert resp2.json()["tool_traces"][0]["status"] == "Error"

        # Turn 3: Streaming SSE
        stream_resp = client.post(
            "/api/chat",
            json={"message": "Thanks!", "session_id": session_id, "stream": True},
            headers=h1,
        )
        assert stream_resp.status_code == 200
        body = stream_resp.text
        assert "event: message_start" in body
        assert "event: text_delta" in body
        assert "event: message_complete" in body

        # Session isolation
        assert client.get(f"/api/chat/sessions/{session_id}", headers=h2).status_code == 404
        assert client.get(f"/api/chat/sessions/{session_id}", headers=h1).status_code == 200
        assert client.delete(f"/api/chat/sessions/{session_id}", headers=h1).status_code == 204
    finally:
        app.dependency_overrides.pop(get_orchestrator, None)
