import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.agent.tool_executor as te_mod
from app.agent.orchestrator import GenieOrchestrator
from app.api.chat import get_orchestrator
from app.auth.security import hash_token
from app.main import app as fastapi_app
from app.models.user import AuthToken, User
from app.observability.collector import TraceCollector
from app.observability.metrics import compute_overview, compute_safety_metrics, compute_tool_metrics
from app.observability.models import AITrace, AITraceEvent
from app.observability.sanitizer import sanitize_metadata


def test_metadata_redaction() -> None:
    raw = {
        "Authorization": "Bearer super-secret-token-123",
        "password": "my-password",
        "api_key": "gsk_1234567890abcdef",
        "nested": {"note": "Called with Bearer abcdef12345 and gsk_zzzzzzzzzzzzzz"},
        "safe": "Bengaluru",
    }
    cleaned = sanitize_metadata(raw)
    assert cleaned["Authorization"] == "[REDACTED]"
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["api_key"] == "[REDACTED]"
    assert "super-secret" not in str(cleaned)
    assert "abcdef12345" not in str(cleaned)
    assert "gsk_zzzz" not in str(cleaned)
    assert cleaned["safe"] == "Bengaluru"


def test_admin_authorization_and_non_admin_blocked(client: TestClient, db_session: Session) -> None:
    # Unauthenticated -> 401
    assert client.get("/api/admin/observability/overview").status_code == 401

    # Normal user -> 403
    tok_user = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    hu = {"Authorization": f"Bearer {tok_user}"}
    assert client.get("/api/admin/observability/overview", headers=hu).status_code == 403
    assert client.get("/api/admin/observability/traces", headers=hu).status_code == 403
    assert client.get("/api/admin/observability/tools", headers=hu).status_code == 403
    assert client.get("/api/admin/observability/safety", headers=hu).status_code == 403

    # Promote user to admin -> 200
    uid = db_session.scalar(select(AuthToken.user_id).where(AuthToken.token_hash == hash_token(tok_user)))
    user = db_session.get(User, uid)
    assert user is not None
    user.is_admin = True
    db_session.commit()

    assert client.get("/api/admin/observability/overview", headers=hu).status_code == 200
    assert client.get("/api/admin/observability/traces", headers=hu).status_code == 200
    tools_resp = client.get("/api/admin/observability/tools", headers=hu)
    assert tools_resp.status_code == 200
    assert len(tools_resp.json()) == 8
    assert client.get("/api/admin/observability/safety", headers=hu).status_code == 200


def test_trace_persistence_parent_child_and_aggregations(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    ).json()["token"]
    uid = db_session.scalar(select(AuthToken.user_id).where(AuthToken.token_hash == hash_token(tok)))
    user = db_session.get(User, uid)
    user.is_admin = True
    db_session.commit()
    h = {"Authorization": f"Bearer {tok}"}

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _mock_call(self, name: str, args: dict, req_id: int = 3):
        if name == "search_restaurants":
            return {"restaurants": [{"id": "R001"}], "count": 1}
        return {"error": "Allergen violation: contains peanut"}

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    monkeypatch.setattr(te_mod.MCPToolExecutor, "call_tool", _mock_call)

    class _Scripted:
        def __init__(self):
            self.items = [
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[SimpleNamespace(id="c1", function=SimpleNamespace(name="search_restaurants", arguments='{"city":"Bengaluru"}'))]))],
                    usage=SimpleNamespace(prompt_tokens=40, completion_tokens=15),
                ),
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[SimpleNamespace(id="c2", function=SimpleNamespace(name="add_to_cart", arguments='{"dish_id":"D0002","quantity":1}'))]))],
                    usage=SimpleNamespace(prompt_tokens=50, completion_tokens=12),
                ),
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="Done.", tool_calls=[]))],
                    usage=SimpleNamespace(prompt_tokens=60, completion_tokens=10),
                ),
            ]

        async def __call__(self, **_kw):
            return self.items.pop(0)

    fake_groq = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_Scripted())))
    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(groq_client=fake_groq)
    try:
        resp = client.post("/api/chat", json={"message": "Find veg food"}, headers=h)
        assert resp.status_code == 200
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)

    traces = client.get("/api/admin/observability/traces", headers=h).json()
    assert traces["total"] == 1
    tid = traces["items"][0]["id"]
    detail = client.get(f"/api/admin/observability/traces/{tid}", headers=h).json()
    ev_types = [e["event_type"] for e in detail["events"]]
    assert "request_received" in ev_types
    assert "context_loaded" in ev_types
    assert "model_request_initiated" in ev_types
    assert "model_response_received" in ev_types
    assert "tool_execution_completed" in ev_types
    assert "tool_execution_failed" in ev_types
    assert "guardrail_blocked" in ev_types
    assert "final_response_completed" in ev_types

    # Verify parent-child link exists
    root = next(e for e in detail["events"] if e["event_type"] == "request_received")
    assert any(e["parent_event_id"] == root["id"] for e in detail["events"] if e["id"] != root["id"])

    # Verify aggregations
    ov = compute_overview(db_session)
    assert ov.total_requests == 1
    assert ov.total_tokens == 187
    assert ov.total_tool_calls == 2
    assert ov.total_tool_failures == 1
    assert ov.total_guardrail_blocks == 1

    tm = {t.tool_name: t for t in compute_tool_metrics(db_session)}
    assert tm["search_restaurants"].execution_count == 1
    assert tm["add_to_cart"].failure_count == 1

    sm = compute_safety_metrics(db_session)
    assert sm.allergen_blocks == 1


def test_tracing_overhead_measurement(db_session: Session) -> None:
    t0 = time.perf_counter()
    collector = TraceCollector(db=db_session, session_id="perf-sess", user_id=1, model="openai/gpt-oss-120b")
    collector.start()
    for i in range(10):
        collector.record("tool_execution_completed", tool_name="search_restaurants", duration_ms=5, metadata={"i": i})
    collector.finish(status="success", total_duration_ms=50, tool_call_count=10)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 2000
    assert db_session.query(AITrace).count() == 1
    assert db_session.query(AITraceEvent).count() == 10
