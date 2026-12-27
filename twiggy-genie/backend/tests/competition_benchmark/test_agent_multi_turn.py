"""Section 8 — Multi-Turn Memory & Quantity Reconciliation Tests (AG021-AG039)."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from app.agent.orchestrator import GenieOrchestrator
from app.agent.safety import extract_constraints, parse_target_quantity
from app.models.chat import ChatSession

from .conftest import make_eval_token


class _FakeToolCall:
    def __init__(self, tc_id: str, name: str, arguments: str):
        self.id = tc_id
        self.function = SimpleNamespace(name=name, arguments=arguments)


class _FakeResp:
    def __init__(self, content: str = "", tool_calls=None):
        msg = SimpleNamespace(content=content, tool_calls=tool_calls or [])
        self.choices = [SimpleNamespace(message=msg)]
        self.usage = SimpleNamespace(prompt_tokens=40, completion_tokens=15)


class _SeqGroq:
    def __init__(self, responses):
        self._r = list(responses)
        self._i = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        r = self._r[self._i]
        self._i += 1
        return r


class _CartStubExecutor:
    def __init__(self, current_qty: int):
        self.qty = current_qty
        self.add_deltas: list[int] = []
        self.trace_id = None

    async def list_tools_for_groq(self):
        return [
            {"type": "function", "function": {"name": n, "description": n, "parameters": {"type": "object", "properties": {}}}}
            for n in ["add_to_cart", "view_cart"]
        ]

    async def call_tool(self, name: str, arguments: dict, req_id: int = 1):
        if name == "view_cart":
            return {"cart_id": 1, "restaurant_id": "R025", "subtotal_paise": 27200 * self.qty, "items": [{"id": 1, "dish_id": "D0601", "dish_name": "Kadai Paneer", "quantity": self.qty, "unit_price_paise": 27200}]}
        if name == "add_to_cart":
            delta = int(arguments["quantity"])
            self.add_deltas.append(delta)
            self.qty += delta
            return {"cart_id": 1, "restaurant_id": "R025", "subtotal_paise": 27200 * self.qty, "items": [{"id": 1, "dish_id": "D0601", "dish_name": "Kadai Paneer", "quantity": self.qty, "unit_price_paise": 27200}]}
        return {}

    async def close(self):
        pass


class TestAgentMultiTurn:
    def test_AG021_to_AG023_constraints_persist_across_turns(self):
        c1 = extract_constraints("Find paneer", {})
        c2 = extract_constraints("Make it vegetarian", c1)
        c3 = extract_constraints("Under ₹500", c2)
        assert c3["diet"] == "veg"
        assert c3["max_budget"] == 500

    def test_AG025_to_AG029_target_quantity_parser(self):
        assert parse_target_quantity("Make it two") == 2
        assert parse_target_quantity("Actually, make it three") == 3
        assert parse_target_quantity("Set quantity to 4") == 4
        assert parse_target_quantity("Add one more") is None
        # AG029: "Not three, just two."
        assert parse_target_quantity("Not three, just two.") == 2, "Missing pattern for 'Not three, just two.'"

    def test_AG026_make_it_two_does_not_triple_cart(self, isolated_env):
        """Critical regression: cart has 1x D0601, user says 'Make it two', LLM passes quantity=2 -> MUST delta=1 (final 2, NOT 3!)."""
        with isolated_env["session_factory"]() as db:
            tok = make_eval_token(isolated_env["client"], diet="veg", city="Bengaluru", budget=5000)
            me = isolated_env["client"].get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
            sess = ChatSession(user_id=me["id"], title="qty-reconcile")
            db.add(sess)
            db.commit()
            db.refresh(sess)

            groq = _SeqGroq([
                _FakeResp(tool_calls=[_FakeToolCall("t1", "add_to_cart", json.dumps({"dish_id": "D0601", "quantity": 2}))]),
                _FakeResp(content="Updated Kadai Paneer to 2."),
            ])
            ex = _CartStubExecutor(current_qty=1)
            orch = GenieOrchestrator(groq_client=groq)
            asyncio.run(orch.run_turn(db, sess, "Make it two", ex))
            assert ex.qty == 2, f"Cart tripled or wrong qty! Expected 2, got {ex.qty}, deltas={ex.add_deltas}"
            assert ex.add_deltas == [1]

    def test_AG035_reduce_quantity_via_chat_reports_limitation_honestly(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            tok = make_eval_token(isolated_env["client"], diet="veg", city="Bengaluru", budget=5000)
            me = isolated_env["client"].get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
            sess = ChatSession(user_id=me["id"], title="qty-reduce")
            db.add(sess)
            db.commit()
            db.refresh(sess)

            groq = _SeqGroq([
                _FakeResp(tool_calls=[_FakeToolCall("t1", "add_to_cart", json.dumps({"dish_id": "D0601", "quantity": 1}))]),
                _FakeResp(content="Please use the cart controls to reduce quantity."),
            ])
            ex = _CartStubExecutor(current_qty=3)
            orch = GenieOrchestrator(groq_client=groq)
            resp = asyncio.run(orch.run_turn(db, sess, "Make it two", ex))
            assert ex.qty == 3  # must NOT add more!
            assert resp.tool_traces[0].status == "Error"
            assert "cannot reduce" in resp.tool_traces[0].result["error"].lower()
