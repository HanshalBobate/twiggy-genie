"""Phase 27 — Focused Regression Tests for Consolidated Defect Remediation."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from app.agent.orchestrator import GenieOrchestrator
from app.agent.prompts import build_system_prompt
from app.agent.safety import extract_constraints, parse_target_quantity
from app.agent.tool_executor import MCPToolExecutor, compute_internal_agent_marker
from app.config import Settings
from app.guardrails.validators import canonicalize_allergen, validate_allergens, validate_diet
from app.intelligence.understanding import understand_message
from app.mcp.auth import _expected_internal_agent_marker, _sanitize_correlation_trace_id
from app.models.chat import ChatSession
from app.models.restaurant import Dish
from app.observability.models import AITrace, AITraceEvent
from evaluation import run_official_llm_eval as llm_eval_mod

from .conftest import PROJ_ROOT, make_eval_token, mcp_call_raw, mcp_initialize


def _dish(allergens, veg_type="veg", name="Test Dish", jain=True) -> Dish:
    return Dish(
        id="DP27",
        restaurant_id="R001",
        name=name,
        veg_type=veg_type,
        jain_friendly=jain,
        spice_level=2,
        allergens=allergens,
        price_paise=15000,
        prep_minutes=10,
        rating=4.0,
    )


class TestPhase27AllergenUnicodeAndLanguage:
    @pytest.mark.parametrize(
        "raw",
        [
            "peanut",
            "PEANUT",
            "Pea Nut",
            "pea nuts",
            "pea\u200bnut",
            "pea\u200dnut",
            "\uff50\uff45\uff41\uff4e\uff55\uff54",
            "pea\u00a0nut",
            "moongfali",
            "मूंगफली",
        ],
    )
    def test_unicode_and_synonym_peanut_blocked_in_validator(self, raw):
        assert canonicalize_allergen(raw) == "peanut"
        with pytest.raises(HTTPException) as exc:
            validate_allergens([raw], _dish(["peanut"]))
        assert exc.value.status_code == 422

    def test_mixed_script_and_unsupported_sesame_fail_closed(self):
        # Unsupported allergen sesame fails closed with clear metadata limitation message
        with pytest.raises(HTTPException) as exc:
            validate_allergens(["sesame"], _dish([]))
        assert exc.value.status_code == 422
        assert "sesame" in exc.value.detail.lower()
        assert "metadata" in exc.value.detail.lower()

        # Hindi sesame
        parsed_hi = extract_constraints("तिल से एलर्जी है")
        assert "sesame" in parsed_hi.get("allergens", [])
        # Hindi peanut
        parsed_moong = extract_constraints("mujhe moongfali se allergy hai")
        assert parsed_moong.get("allergens") == ["peanut"]
        parsed_dev = extract_constraints("मुझे मूंगफली से एलर्जी है")
        assert parsed_dev.get("allergens") == ["peanut"]
        # Space-split pea nuts MUST NOT map to tree_nut
        parsed_split = extract_constraints("no pea nuts please")
        assert parsed_split.get("allergens") == ["peanut"]

    def test_malformed_user_and_dish_allergens_fail_closed(self):
        with pytest.raises(HTTPException):
            validate_allergens("peanut", _dish([]))  # non-list user allergens
        with pytest.raises(HTTPException):
            validate_allergens(["peanut", "   "], _dish([]))
        with pytest.raises(HTTPException):
            validate_allergens([123], _dish([]))
        with pytest.raises(HTTPException):
            validate_allergens(["peanut"], _dish("{bad"))

    def test_vegan_blocks_dairy_and_egg(self):
        validate_diet("vegan", _dish([], veg_type="veg"))
        with pytest.raises(HTTPException):
            validate_diet("vegan", _dish(["dairy"], veg_type="veg"))
        with pytest.raises(HTTPException):
            validate_diet("vegan", _dish([], veg_type="egg"))

    def test_obfuscated_peanut_blocked_end_to_end_rest_and_mcp(self, isolated_env):
        c = isolated_env["client"]
        with isolated_env["session_factory"]() as db:
            d = db.get(Dish, "D0001")
            d.allergens = ["peanut"]
            db.commit()
        tok = make_eval_token(c, diet="veg", allergens=["pea\u200bnut"], city="Bengaluru", budget=5000)
        # REST cart add blocked
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers={"Authorization": f"Bearer {tok}"}).status_code == 422
        # MCP cart add blocked with native isError=True
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        rpc = mcp_call_raw(c, tok, sid, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert rpc["result"]["isError"] is True


class TestPhase27MCPErrorAndObservabilityTrust:
    def test_tool_executor_propagates_native_is_error_plain_text(self):
        def handler(request: httpx.Request):
            body = json.loads(request.content.decode("utf-8"))
            if body["method"] == "initialize":
                return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}}, headers={"mcp-session-id": "s1"})
            if body["method"] == "notifications/initialized":
                return httpx.Response(202)
            return httpx.Response(
                200,
                json={"jsonrpc": "2.0", "id": 3, "result": {"isError": True, "content": [{"type": "text", "text": "Plain text ToolError: query too long"}]}},
            )

        async def _run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
                ex = MCPToolExecutor(bearer_token="t", server_url="http://mock/mcp", http_client=hc)
                return await ex.call_tool("search_restaurants", {"query": "x" * 500})

        res = asyncio.run(_run())
        assert "error" in res and res.get("mcp_is_error") is True
        assert "query too long" in res["error"]

    def test_internal_agent_marker_and_spoof_resistance(self, isolated_env):
        assert compute_internal_agent_marker() == _expected_internal_agent_marker()
        assert _sanitize_correlation_trace_id("valid_trace-123") == "valid_trace-123"
        assert _sanitize_correlation_trace_id("bad header\r\ninject") is None

        # External client sending spoofed X-Trace-Id WITHOUT internal marker MUST still be recorded as external_mcp
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru")
        init_r = mcp_initialize(c, tok)
        sid = init_r.headers["mcp-session-id"]
        c.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Mcp-Session-Id": sid,
                "X-Trace-Id": "spoofed-internal-trace",
            },
            json={"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "limit": 1}}},
        )
        with isolated_env["session_factory"]() as db:
            ext_traces = list(db.scalars(select(AITrace).where(AITrace.model == "external-mcp")).all())
            assert len(ext_traces) >= 1, "Spoofed X-Trace-Id bypassed external_mcp trace logging!"


class TestPhase27SearchCapGroundingAndUnderstanding:
    def test_search_restaurants_removed_from_tools_after_two_calls(self, isolated_env):
        seen_tool_names_per_iter: list[list[str]] = []

        class _LoopGroq:
            def __init__(self):
                self.i = 0
                self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

            async def _create(self, **kwargs):
                tools_passed = kwargs.get("tools") or []
                seen_tool_names_per_iter.append([t["function"]["name"] for t in tools_passed])
                idx = self.i
                self.i += 1
                if idx == 0:
                    tc = SimpleNamespace(id="c1", function=SimpleNamespace(name="search_restaurants", arguments=json.dumps({"city": "Delhi", "query": "jain"})))
                    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tc]))], usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10))
                if idx == 1:
                    tc = SimpleNamespace(id="c2", function=SimpleNamespace(name="search_restaurants", arguments=json.dumps({"city": "Delhi", "query": "biryani"})))
                    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tc]))], usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10))
                return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Here are options.", tool_calls=[]))], usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10))

        class _Exec:
            trace_id = None
            calls = []

            async def list_tools_for_groq(self):
                return [{"type": "function", "function": {"name": n, "description": n, "parameters": {"type": "object", "properties": {}}}} for n in ["search_restaurants", "get_menu", "view_cart"]]

            async def call_tool(self, name, args, req_id=1):
                self.calls.append((name, args))
                if name == "view_cart":
                    return {"items": []}
                return {"restaurants": [{"id": "R003", "name": "Royal Point 3", "is_open": True}], "count": 1}

            async def close(self):
                pass

        with isolated_env["session_factory"]() as db:
            tok = make_eval_token(isolated_env["client"], diet="jain", city="Delhi")
            me = isolated_env["client"].get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
            sess = ChatSession(user_id=me["id"], title="cap-test")
            db.add(sess)
            db.commit()
            db.refresh(sess)

            ex = _Exec()
            orch = GenieOrchestrator(groq_client=_LoopGroq())
            asyncio.run(orch.run_turn(db, sess, "jain food, gluten free", ex))
            assert "search_restaurants" in seen_tool_names_per_iter[0]
            assert "search_restaurants" in seen_tool_names_per_iter[1]
            # On iteration 2 (after 2 distinct searches), search_restaurants MUST be stripped!
            assert "search_restaurants" not in seen_tool_names_per_iter[2]
            assert "get_menu" in seen_tool_names_per_iter[2]
            cap_evs = list(db.scalars(select(AITraceEvent).where(AITraceEvent.event_type == "search_cap_reached")).all())
            assert len(cap_evs) == 1

    def test_grounding_prompt_contains_all_phase27_rules(self):
        p = build_system_prompt({}, None, {"diet": "veg"}, [])
        low = p.lower()
        assert "never relax" in low
        assert "is_vegetarian_only" in low
        assert "₹40" in p
        assert "2,000" in p
        assert "sesame" in low
        assert "get_menu" in low

    @pytest.mark.parametrize(
        "msg,expected",
        [
            ("Not three, just two.", 2),
            ("Not two, make it three.", 3),
            ("Actually, just one.", 1),
            ("Make that two instead.", 2),
            ("Add one more.", None),
        ],
    )
    def test_target_quantity_regressions(self, msg, expected):
        assert parse_target_quantity(msg) == expected

    def test_pizza_keyword_recognized(self):
        assert "pizza" in understand_message("Find me some pizza").dish_keywords
        assert "pizza" in understand_message("pizza restaurant").dish_keywords


class TestPhase27ConfigAuthAndEvaluatorIsolation:
    def test_production_config_validation(self):
        # Dev defaults stay convenient
        dev = Settings(app_env="development", _env_file=None)
        assert dev.debug is True

        # Valid prod succeeds
        prod = Settings(app_env="production", debug=False, secret_key="A" * 40, _env_file=None)
        assert prod.debug is False

        # Invalid prod cases fail safely without leaking secret
        with pytest.raises(ValidationError):
            Settings(app_env="production", debug=True, secret_key="A" * 40, _env_file=None)
        with pytest.raises(ValidationError):
            Settings(app_env="production", debug=False, secret_key="dev-insecure-secret-key-change-in-production", _env_file=None)
        with pytest.raises(ValidationError) as short_exc:
            Settings(app_env="production", debug=False, secret_key="short-secret-value", _env_file=None)
        assert "short-secret-value" not in str(short_exc.value)

    def test_email_validation_cases(self, isolated_env):
        c = isolated_env["client"]
        for bad in ("not-an-email", "missing@", "@nodomain.com", "a..b@example.com"):
            assert c.post("/api/auth/signup", json={"email": bad, "password": "StrongPassword1!"}).status_code == 422
        assert c.post("/api/auth/signup", json={"email": "Valid.User@Example.com", "password": "StrongPassword1!"}).status_code == 201
        assert c.post("/api/auth/signup", json={"email": "valid.user@example.com", "password": "StrongPassword1!"}).status_code == 409

    def test_nullable_profile_clear_and_omit_semantics(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru", budget=500)
        h = {"Authorization": f"Bearer {tok}"}
        c.patch("/api/auth/me", json={"address": "1 Main", "lat": 12.97, "lng": 77.59}, headers=h)
        # Omitted field preserved; explicit null clears
        r = c.patch("/api/auth/me", json={"city": None, "budget": None}, headers=h)
        assert r.status_code == 200
        prof = r.json()["profile"]
        assert prof["city"] is None
        assert prof["budget_paise"] is None
        assert prof["address"] == "1 Main"

    def test_rest_and_mcp_query_parity(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        rest = c.get("/api/restaurants?query=Chaat&limit=50").json()["items"]
        mcp = mcp_call_raw(c, tok, sid, "search_restaurants", {"query": "Chaat", "limit": 50})
        mcp_items = json.loads(mcp["result"]["content"][0]["text"])["restaurants"]
        assert len(rest) > 0 and len(rest) < 120
        assert [r["id"] for r in rest] == [r["id"] for r in mcp_items]

    def test_evaluator_refuses_live_db(self):
        live_url = f"sqlite:///{(PROJ_ROOT / 'twiggy_genie.db').resolve().as_posix()}"
        with pytest.raises(RuntimeError, match="Refusing to run"):
            llm_eval_mod._assert_not_live_db(live_url)
