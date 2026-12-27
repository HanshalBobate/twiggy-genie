"""Section 8 — Agent Behavior, Tool Selection, Search-Loop & Malformed-JSON Recovery."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from groq import BadRequestError
import httpx

from app.agent.orchestrator import GenieOrchestrator, _call_groq_with_retry
from app.agent.safety import extract_constraints
from app.intelligence.understanding import understand_message
from app.models.chat import ChatSession
from app.models.user import User

from .conftest import make_eval_token


class _FakeToolCall:
    def __init__(self, tc_id: str, name: str, arguments: str):
        self.id = tc_id
        self.function = SimpleNamespace(name=name, arguments=arguments)


class _FakeResp:
    def __init__(self, content: str = "", tool_calls=None, p_tok=50, c_tok=20):
        msg = SimpleNamespace(content=content, tool_calls=tool_calls or [])
        self.choices = [SimpleNamespace(message=msg)]
        self.usage = SimpleNamespace(prompt_tokens=p_tok, completion_tokens=c_tok)


class _ScriptedGroq:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        idx = self.calls
        self.calls += 1
        item = self._responses[idx]
        if isinstance(item, Exception):
            raise item
        return item


class _StubMCPExecutor:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.trace_id = None
        self.mcp_calls_count = 0

    async def list_tools_for_groq(self):
        return [
            {"type": "function", "function": {"name": n, "description": n, "parameters": {"type": "object", "properties": {}}}}
            for n in ["search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"]
        ]

    async def call_tool(self, name: str, arguments: dict, req_id: int = 1):
        self.calls.append((name, dict(arguments)))
        self.mcp_calls_count += 1
        if name == "view_cart":
            return {"cart_id": 1, "restaurant_id": None, "subtotal_paise": 0, "items": []}
        if name == "search_restaurants":
            return {"restaurants": [{"id": "R001", "name": "Chaat Hub 1", "city": "Bengaluru", "cuisine": "South Indian", "rating": 4.2, "is_open": True, "estimated_delivery_minutes": 30}], "count": 1}
        if name == "get_menu":
            return {"restaurant": {"id": "R001", "name": "Chaat Hub 1", "city": "Bengaluru", "is_open": True}, "dishes": [{"id": "D0001", "name": "Mysore Masala Dosa", "veg_type": "veg", "allergens": [], "price_paise": 34300}]}
        return {"ok": True}

    async def close(self):
        pass


class TestAgentBehavior:
    @pytest.mark.parametrize(
        "msg,expect_key,expect_val",
        [
            ("I want something spicy", "spice_preference", "spicy"),
            ("Show me vegetarian options", "diet", "veg"),
            ("I am Jain", "diet", "jain"),
            ("I am eggetarian", "diet", "eggetarian"),
            ("I am lactose intolerant", "allergens", ["dairy"]),
            ("No peanuts", "allergens", ["peanut"]),
            ("No nuts", "allergens", ["tree_nut"]),
            ("I have a ₹500 budget", "max_budget", 500),
            ("Keep it under ₹350 including delivery", "max_budget", 350),
        ],
    )
    def test_AG002_to_AG013_constraint_extraction(self, msg, expect_key, expect_val):
        parsed = extract_constraints(msg)
        assert parsed.get(expect_key) == expect_val, f"{msg!r} -> {parsed}"

    def test_AG001_pizza_keyword_understanding(self):
        u = understand_message("Find me some pizza")
        assert "pizza" in u.dish_keywords, f"'pizza' not recognized in DISH_KEYWORDS: {u}"

    def test_AG015_AG016_vague_requests_ask_clarification_without_profile(self):
        for msg in ("Something good", "Surprise me"):
            u = understand_message(msg, existing_session={}, saved_profile={})
            assert u.clarification_needed is True, f"{msg!r} should ask clarification"

    def test_AG017_order_my_usual_flagged_history(self):
        u = understand_message("Order my usual")
        assert u.references_history is True

    def test_search_loop_dedup_prevents_six_searches(self, isolated_env):
        """Reproduces search-loop scenario: 6 search_restaurants calls must be capped/deduped."""
        with isolated_env["session_factory"]() as db:
            tok = make_eval_token(isolated_env["client"], diet="veg", city="Bengaluru")
            me = isolated_env["client"].get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
            sess = ChatSession(user_id=me["id"], title="loop-test")
            db.add(sess)
            db.commit()
            db.refresh(sess)

            script = [
                _FakeResp(tool_calls=[_FakeToolCall("c1", "search_restaurants", json.dumps({"city": "Bengaluru", "query": "a"}))]),
                _FakeResp(tool_calls=[_FakeToolCall("c2", "search_restaurants", json.dumps({"city": "Bengaluru", "query": "b"}))]),
                _FakeResp(tool_calls=[_FakeToolCall("c3", "search_restaurants", json.dumps({"city": "Bengaluru", "query": "c"}))]),
                _FakeResp(tool_calls=[_FakeToolCall("c4", "search_restaurants", json.dumps({"city": "Bengaluru", "query": "d"}))]),
                _FakeResp(content="Here is Chaat Hub 1."),
            ]
            orch = GenieOrchestrator(groq_client=_ScriptedGroq(script))
            ex = _StubMCPExecutor()
            resp = asyncio.run(orch.run_turn(db, sess, "Find vegetarian food", ex))
            real_searches = [c for c in ex.calls if c[0] == "search_restaurants"]
            assert len(real_searches) <= 2, f"Search loop NOT capped! Real MCP searches={len(real_searches)}"
            assert "Chaat Hub 1" in resp.reply

    def test_malformed_tool_json_recovery_bounded(self):
        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        err_resp = httpx.Response(400, request=req, json={"error": {"message": "tool_use_failed: bad json"}})
        bad_exc = BadRequestError("tool_use_failed", response=err_resp, body={"error": {"code": "tool_use_failed"}})
        fake = _ScriptedGroq([bad_exc, _FakeResp(content="Recovered OK")])
        out = asyncio.run(_call_groq_with_retry(fake, messages=[{"role": "user", "content": "hi"}], model="m"))
        assert fake.calls == 2
        assert out.choices[0].message.content == "Recovered OK"

        # Exhausting 2 retries raises cleanly (bounded!)
        fake_fail = _ScriptedGroq([bad_exc, bad_exc, bad_exc, bad_exc])
        with pytest.raises(BadRequestError):
            asyncio.run(_call_groq_with_retry(fake_fail, messages=[{"role": "user", "content": "hi"}], model="m"))
        assert fake_fail.calls == 3

    def test_malformed_tool_args_in_orchestrator_not_executed(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            tok = make_eval_token(isolated_env["client"], diet="veg", city="Bengaluru")
            me = isolated_env["client"].get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
            sess = ChatSession(user_id=me["id"], title="bad-json-args")
            db.add(sess)
            db.commit()
            db.refresh(sess)

            script = [
                _FakeResp(tool_calls=[_FakeToolCall("c1", "add_to_cart", "{broken json")]),
                _FakeResp(content="Sorry, I couldn't parse that action."),
            ]
            orch = GenieOrchestrator(groq_client=_ScriptedGroq(script))
            ex = _StubMCPExecutor()
            resp = asyncio.run(orch.run_turn(db, sess, "add something", ex))
            assert not any(name == "add_to_cart" for name, _ in ex.calls)
            assert resp.tool_traces[0].status == "Error"
