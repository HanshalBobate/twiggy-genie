"""Section 17 (G1) — Observability & Trace Security Tests (OBS001-OBS015)."""
from __future__ import annotations

import json

from sqlalchemy import select

from app.models.user import User
from app.observability.models import AITrace, AITraceEvent
from app.observability.collector import TraceCollector

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize


def _auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


class TestObservability:
    def test_OBS001_to_OBS007_OBS013_trace_lifecycle_and_order(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            tracer = TraceCollector(db=db, session_id="s-obs-1", user_id=42, model="test-model")
            tracer.start()
            tracer.record("request_received", metadata={"msg_len": 10})
            tracer.record("intelligence_extracted", metadata={"diet": "veg"})
            tracer.record("tool_execution_completed", tool_name="search_restaurants", status="ok", duration_ms=12)
            tracer.record("guardrail_blocked", tool_name="add_to_cart", status="blocked", metadata={"reason": "peanut"})
            tracer.record("final_response_completed", status="ok", duration_ms=25)
            tracer.finish(status="success", total_duration_ms=25, tool_call_count=1, guardrail_block_count=1)

            tr = db.get(AITrace, tracer.trace_id)
            assert tr is not None and tr.status == "success"
            evs = list(db.scalars(select(AITraceEvent).where(AITraceEvent.trace_id == tracer.trace_id).order_by(AITraceEvent.id.asc())).all())
            assert [e.event_type for e in evs] == [
                "request_received",
                "intelligence_extracted",
                "tool_execution_completed",
                "guardrail_blocked",
                "final_response_completed",
            ]

    def test_OBS009_OBS010_admin_authorization(self, isolated_env):
        c = isolated_env["client"]
        tok_user = make_eval_token(c)
        tok_admin = make_eval_token(c)
        admin_me = c.get("/api/auth/me", headers=_auth(tok_admin)).json()
        with isolated_env["session_factory"]() as db:
            u = db.get(User, admin_me["id"])
            u.is_admin = True
            db.commit()

        assert c.get("/api/admin/observability/overview").status_code == 401
        assert c.get("/api/admin/observability/overview", headers=_auth(tok_user)).status_code == 403
        assert c.get("/api/admin/observability/traces", headers=_auth(tok_user)).status_code == 403
        assert c.get("/api/admin/observability/overview", headers=_auth(tok_admin)).status_code == 200
        assert c.get("/api/admin/observability/traces", headers=_auth(tok_admin)).status_code == 200

    def test_OBS011_OBS012_traces_redact_tokens_and_secrets(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 1})
        with isolated_env["session_factory"]() as db:
            tracer = TraceCollector(db=db, session_id="s-sec", user_id=1, model="m")
            tracer.start()
            tracer.record("request_received", metadata={"authorization": f"Bearer {tok}", "password": "SuperSecretPassword!"})
            tracer.finish(status="success", total_duration_ms=10)
            evs = list(db.scalars(select(AITraceEvent).where(AITraceEvent.trace_id == tracer.trace_id)).all())
            dump = json.dumps([e.metadata_json for e in evs])
            assert tok not in dump
            assert "SuperSecretPassword!" not in dump

    def test_OBS014_external_mcp_error_recorded_in_trace(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg")
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        mcp_call_raw(c, tok, sid, "add_to_cart", {"dish_id": "D0002", "quantity": 1})
        with isolated_env["session_factory"]() as db:
            traces = list(db.scalars(select(AITrace).where(AITrace.model == "external-mcp")).all())
            assert len(traces) >= 1
            assert any(t.tool_failure_count == 1 for t in traces)
