"""Section 15 — Local Performance Regression Smoke Checks (in-process SQLite, non-LLM)."""
from __future__ import annotations

import time

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize


class TestPerformanceRegressions:
    def test_PERF_health_and_search_latency_sanity(self, isolated_env):
        c = isolated_env["client"]
        t0 = time.perf_counter()
        for _ in range(20):
            assert c.get("/api/health").status_code == 200
        health_avg_ms = ((time.perf_counter() - t0) / 20) * 1000
        assert health_avg_ms < 250, f"Health avg too slow: {health_avg_ms:.1f} ms"

        t1 = time.perf_counter()
        for _ in range(20):
            assert c.get("/api/restaurants?city=Bengaluru&limit=20").status_code == 200
        search_avg_ms = ((time.perf_counter() - t1) / 20) * 1000
        assert search_avg_ms < 500, f"REST search avg too slow: {search_avg_ms:.1f} ms"

    def test_PERF_mcp_search_and_menu_sanity(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru")
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        t0 = time.perf_counter()
        for _ in range(10):
            r = mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 10})
            assert r.get("result") is not None
        mcp_avg_ms = ((time.perf_counter() - t0) / 10) * 1000
        assert mcp_avg_ms < 500, f"MCP search avg too slow: {mcp_avg_ms:.1f} ms"
