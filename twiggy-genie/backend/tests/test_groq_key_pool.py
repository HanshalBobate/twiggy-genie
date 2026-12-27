"""Unit tests for multi-key Groq API failover and cooldown handling."""
from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import httpx
import pytest
from groq import AuthenticationError, BadRequestError, InternalServerError, RateLimitError

from app.agent.groq_pool import GroqKeyPool, parse_api_keys
from app.config import Settings


def _make_rate_limit(retry_after: str | None = None) -> RateLimitError:
    headers = {"retry-after": retry_after} if retry_after is not None else {}
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(429, headers=headers, request=req)
    return RateLimitError("rate limited", response=resp, body={"error": {"message": "rate limited"}})


def _make_auth_error() -> AuthenticationError:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(401, request=req)
    return AuthenticationError("invalid key", response=resp, body={"error": {"message": "invalid key"}})


def _make_server_error() -> InternalServerError:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(500, request=req)
    return InternalServerError("server error", response=resp, body={"error": {"message": "server error"}})


def _make_bad_request(msg: str) -> BadRequestError:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(400, request=req)
    return BadRequestError(msg, response=resp, body={"error": {"message": msg}})


def _ok_response(text: str = "ok") -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=[]))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
    )


class _FakeClient:
    def __init__(self, key: str, outcomes: list):
        self.key = key
        self._outcomes = list(outcomes)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls += 1
        outcome = self._outcomes.pop(0) if self._outcomes else _ok_response(f"from:{self.key}")
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def test_parse_api_keys_formats_and_deduplicates():
    keys = parse_api_keys(
        '  "test_key_a"  ',
        "test_key_b, test_key_a;\ntest_key_c\r\n  'test_key_d' , ",
    )
    assert keys == ["test_key_a", "test_key_b", "test_key_c", "test_key_d"]


def test_settings_get_groq_api_keys_merges_single_and_list():
    s = Settings(
        app_env="development",
        groq_api_key="key_one",
        groq_api_keys="key_two, key_one, key_three",
    )
    assert s.get_groq_api_keys() == ["key_one", "key_two", "key_three"]


def test_failover_hops_on_daily_429_and_sticks_to_healthy_key():
    async def _run():
        clients: dict[str, _FakeClient] = {}
        events: list[dict] = []

        def factory(key: str, _timeout: float):
            if key == "secret-key-1":
                c = _FakeClient(key, [_make_rate_limit(retry_after="864")])
            else:
                c = _FakeClient(key, [_ok_response("ok-2a"), _ok_response("ok-2b")])
            clients[key] = c
            return c

        pool = GroqKeyPool(
            ["secret-key-1", "secret-key-2", "secret-key-3"],
            default_cooldown_seconds=900,
            client_factory=factory,
        )

        resp1, slot1, fo1 = await pool.create_chat_completion(
            on_failover=events.append,
            model="openai/gpt-oss-120b",
            messages=[],
        )
        assert resp1.choices[0].message.content == "ok-2a"
        assert slot1 == 2
        assert fo1 == 1
        assert len(events) == 1
        assert events[0]["failed_slot"] == 1
        assert events[0]["next_slot"] == 2
        assert "secret-key-1" not in str(events)
        assert "secret-key-2" not in str(events)

        # Next call should go straight to slot 2 without touching exhausted slot 1
        resp2, slot2, fo2 = await pool.create_chat_completion(
            model="openai/gpt-oss-120b",
            messages=[],
        )
        assert resp2.choices[0].message.content == "ok-2b"
        assert slot2 == 2
        assert fo2 == 0
        assert clients["secret-key-1"].calls == 1
        assert clients["secret-key-2"].calls == 2
        assert pool.status_summary() == {
            "total_keys": 3,
            "ready_keys": 2,
            "cooling_down_keys": 1,
            "active_slot": 2,
        }

    asyncio.run(_run())


def test_failover_handles_401_and_500_without_leaking_keys(caplog):
    async def _run():
        def factory(key: str, _timeout: float):
            if key == "bad-secret-alpha":
                return _FakeClient(key, [_make_auth_error()])
            if key == "flaky-secret-beta":
                return _FakeClient(key, [_make_server_error()])
            return _FakeClient(key, [_ok_response("ok-3")])

        pool = GroqKeyPool(
            ["bad-secret-alpha", "flaky-secret-beta", "good-secret-gamma"],
            client_factory=factory,
        )

        with caplog.at_level(logging.WARNING):
            resp, slot, failovers = await pool.create_chat_completion(
                model="openai/gpt-oss-120b",
                messages=[],
            )

        assert resp.choices[0].message.content == "ok-3"
        assert slot == 3
        assert failovers == 2
        joined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
        assert "bad-secret-alpha" not in joined_logs
        assert "flaky-secret-beta" not in joined_logs
        assert "good-secret-gamma" not in joined_logs

    asyncio.run(_run())


def test_tool_use_failed_retries_on_same_key_without_hopping():
    async def _run():
        clients: dict[str, _FakeClient] = {}

        def factory(key: str, _timeout: float):
            if key == "k1":
                c = _FakeClient(key, [_make_bad_request("tool_use_failed: bad json"), _ok_response("fixed")])
            else:
                c = _FakeClient(key, [_ok_response("should-not-use")])
            clients[key] = c
            return c

        pool = GroqKeyPool(["k1", "k2"], client_factory=factory)
        resp, slot, failovers = await pool.create_chat_completion(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": "hi"}],
        )
        assert resp.choices[0].message.content == "fixed"
        assert slot == 1
        assert failovers == 0
        assert clients["k1"].calls == 2
        assert "k2" not in clients

    asyncio.run(_run())


def test_all_keys_exhausted_raises_rate_limit_cleanly():
    async def _run():
        def factory(key: str, _timeout: float):
            return _FakeClient(key, [_make_rate_limit(retry_after="864")])

        pool = GroqKeyPool(["k1", "k2"], client_factory=factory)
        with pytest.raises(RateLimitError):
            await pool.create_chat_completion(model="openai/gpt-oss-120b", messages=[])

    asyncio.run(_run())


def test_no_keys_raises_runtime_error():
    async def _run():
        pool = GroqKeyPool([])
        with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
            await pool.create_chat_completion(model="openai/gpt-oss-120b", messages=[])

    asyncio.run(_run())
