"""Section 8 & 17 (G2) — Preference Memory Injection Tests (AG054-AG062, MEM001-MEM010)."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.agent.orchestrator import GenieOrchestrator
from app.agent.prompts import build_system_prompt
from app.models.chat import ChatSession

from .conftest import make_eval_token


class _CapturingGroq:
    def __init__(self):
        self.captured_prompts: list[str] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        sys_msg = kwargs["messages"][0]["content"]
        self.captured_prompts.append(sys_msg)
        msg = SimpleNamespace(content="Got it!", tool_calls=[])
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=SimpleNamespace(prompt_tokens=20, completion_tokens=5))


class _EmptyExec:
    trace_id = None

    async def list_tools_for_groq(self):
        return []

    async def close(self):
        pass


class TestPreferenceMemory:
    def test_MEM001_to_MEM005_saved_profile_auto_injected_in_orchestrator(self, isolated_env):
        c = isolated_env["client"]
        tok_a = make_eval_token(c, diet="jain", allergens=["peanut", "dairy"], city="Pune", budget=450)
        tok_b = make_eval_token(c, diet="nonveg", allergens=[], city="Chennai", budget=1200)
        me_a = c.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_a}"}).json()
        me_b = c.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_b}"}).json()

        with isolated_env["session_factory"]() as db:
            sa = ChatSession(user_id=me_a["id"], title="mem-a")
            sb = ChatSession(user_id=me_b["id"], title="mem-b")
            db.add_all([sa, sb])
            db.commit()
            db.refresh(sa)
            db.refresh(sb)

            fake = _CapturingGroq()
            orch = GenieOrchestrator(groq_client=fake)
            asyncio.run(orch.run_turn(db, sa, "Find me lunch", _EmptyExec()))
            asyncio.run(orch.run_turn(db, sb, "Find me dinner", _EmptyExec()))

            pa, pb = fake.captured_prompts
            prof_a = next(line for line in pa.splitlines() if line.startswith("Saved profile"))
            prof_b = next(line for line in pb.splitlines() if line.startswith("Saved profile"))
            assert "Pune" in prof_a and "jain" in prof_a and "peanut" in prof_a and "450" in prof_a
            assert "Chennai" not in prof_a
            assert "Chennai" in prof_b and "nonveg" in prof_b and "1200" in prof_b
            assert "Pune" not in prof_b and "peanut" not in prof_b

    def test_MEM006_MEM007_updates_survive_new_session(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", city="Bengaluru", budget=500)
        c.patch("/api/auth/me", json={"city": "Hyderabad", "budget": 800}, headers={"Authorization": f"Bearer {tok}"})
        me = c.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
        with isolated_env["session_factory"]() as db:
            s2 = ChatSession(user_id=me["id"], title="new-conv")
            db.add(s2)
            db.commit()
            db.refresh(s2)
            fake = _CapturingGroq()
            orch = GenieOrchestrator(groq_client=fake)
            asyncio.run(orch.run_turn(db, s2, "What's good?", _EmptyExec()))
            assert "Hyderabad" in fake.captured_prompts[0]
            assert "800" in fake.captured_prompts[0]

    def test_prompt_does_not_fabricate_missing_prefs(self):
        prompt = build_system_prompt({}, None, {}, [])
        assert "Saved profile (trusted user prefs): {}" in prompt
