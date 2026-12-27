"""Section 7 — MCP Protocol Tests (MCP001-MCP023, MCP039-MCP049 + outputSchema audit)."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body

EXPECTED_8_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


class TestMCPProtocol:
    def test_MCP001_MCP002_canonical_no_redirect(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        r = mcp_initialize(c, tok, path="/mcp")
        assert r.status_code == 200
        assert "mcp-session-id" in r.headers

    def test_MCP003_trailing_slash_works(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        r = mcp_initialize(c, tok, path="/mcp/")
        assert r.status_code == 200

    def test_MCP004_to_MCP006_handshake_and_version(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        r = mcp_initialize(c, tok, protocol_version="2025-03-26")
        assert r.status_code == 200
        body = r.json()["result"]
        assert "protocolVersion" in body
        assert "capabilities" in body
        assert body["serverInfo"]["name"] == "Twiggy Genie"

    def test_MCP007_to_MCP011_exact_eight_tools(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        r = c.post(
            "/mcp",
            follow_redirects=False,
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Mcp-Session-Id": sid,
            },
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert r.status_code == 200
        tools = r.json()["result"]["tools"]
        names = [t["name"] for t in tools]
        assert len(names) == 8
        assert len(set(names)) == 8
        assert set(names) == EXPECTED_8_TOOLS
        # No user_id parameter on any tool
        for t in tools:
            props = t.get("inputSchema", {}).get("properties", {})
            assert "user_id" not in props, f"Tool {t['name']} exposes user_id!"

    def test_MCP012_to_MCP018_input_schemas_and_type_validation(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        r = c.post(
            "/mcp",
            follow_redirects=False,
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Mcp-Session-Id": sid,
            },
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        tools = {t["name"]: t for t in r.json()["result"]["tools"]}
        assert all("inputSchema" in t for t in tools.values())
        assert "restaurant_id" in tools["get_menu"]["inputSchema"].get("required", [])
        assert "dish_id" in tools["add_to_cart"]["inputSchema"].get("required", [])
        assert "confirmation_id" in tools["place_order"]["inputSchema"].get("required", [])
        assert "order_id" in tools["track_order"]["inputSchema"].get("required", [])
        assert "order_id" in tools["cancel_order"]["inputSchema"].get("required", [])
        # Wrong type -> isError=True or JSON-RPC error
        is_err, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "add_to_cart", {"dish_id": "D0001", "quantity": "not-an-int"}))
        assert is_err is True
        # Missing required field -> error
        is_err2, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "get_menu", {}))
        assert is_err2 is True

    def test_MCP_output_schema_coverage_audit(self, isolated_env):
        """Checks which of the 8 tools publish formal MCP outputSchema."""
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        r = c.post(
            "/mcp",
            follow_redirects=False,
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Mcp-Session-Id": sid,
            },
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        tools = r.json()["result"]["tools"]
        with_out = sorted(t["name"] for t in tools if t.get("outputSchema"))
        without_out = sorted(t["name"] for t in tools if not t.get("outputSchema"))
        # Assert strictly to surface the known 2/8 gap honestly
        assert len(with_out) == 8, f"Only {len(with_out)}/8 tools expose outputSchema. With={with_out}, Without={without_out}"

    def test_MCP019_to_MCP022_auth_errors(self, isolated_env):
        c = isolated_env["client"]
        r_missing = c.post("/mcp", follow_redirects=False, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Accept": "application/json, text/event-stream"})
        r_bad = c.post("/mcp", follow_redirects=False, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Authorization": "Bearer wrong", "Accept": "application/json, text/event-stream"})
        assert r_missing.status_code == 401
        assert r_bad.status_code == 401

    def test_MCP043_session_delete(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        r_del = c.delete(
            "/mcp",
            headers={
                "Authorization": f"Bearer {tok}",
                "Accept": "application/json, text/event-stream",
                "Mcp-Session-Id": sid,
            },
        )
        assert r_del.status_code in (200, 204, 405)

    def test_MCP044_concurrent_mcp_requests(self, isolated_env):
        """Test real concurrent Streamable HTTP /mcp calls via a fresh uvicorn subprocess.

        Starlette's TestClient portal deadlocks on concurrent MCP requests, and mcp==2.4.1's
        StreamableHTTPSessionManager.run() is single-use per process; a subprocess tests true
        multi-request HTTP concurrency cleanly against the isolated temp SQLite database.
        """
        import os
        import socket
        import subprocess
        import sys
        import threading
        import time
        from pathlib import Path
        import httpx

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

        backend_dir = Path(__file__).resolve().parent.parent.parent
        env = dict(os.environ)
        env["DATABASE_URL"] = f"sqlite:///{isolated_env['db_path'].as_posix()}"
        env["MCP_SERVER_URL"] = f"http://127.0.0.1:{port}/mcp"
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
            cwd=str(backend_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        base = f"http://127.0.0.1:{port}"
        mcp_url = f"{base}/mcp"
        try:
            deadline = time.monotonic() + 15.0
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"uvicorn exited early: {proc.stderr.read().decode('utf-8', 'ignore')[:500]}")
                try:
                    if httpx.get(f"{base}/api/health", timeout=1.0).status_code == 200:
                        ready = True
                        break
                except Exception:
                    time.sleep(0.15)
            assert ready, "Ephemeral uvicorn server did not become ready in 15s"

            tok = httpx.post(
                f"{base}/api/eval/token",
                json={"diet": "veg", "city": "Bengaluru", "budget": 5000},
                timeout=10.0,
            ).json()["token"]
            init = httpx.post(
                mcp_url,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "mcp044", "version": "1.0.0"},
                    },
                },
                headers={
                    "Authorization": f"Bearer {tok}",
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                },
                timeout=10.0,
            )
            assert init.status_code == 200
            sid = init.headers["mcp-session-id"]
            barrier = threading.Barrier(8)

            def _search(i: int):
                barrier.wait()
                r = httpx.post(
                    mcp_url,
                    json={
                        "jsonrpc": "2.0",
                        "id": 100 + i,
                        "method": "tools/call",
                        "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "limit": 5}},
                    },
                    headers={
                        "Authorization": f"Bearer {tok}",
                        "Accept": "application/json, text/event-stream",
                        "Content-Type": "application/json",
                        "Mcp-Session-Id": sid,
                    },
                    timeout=15.0,
                )
                assert r.status_code == 200
                return parse_mcp_tool_body(r.json())

            with ThreadPoolExecutor(max_workers=8) as ex:
                results = list(ex.map(_search, range(8)))
            assert all((not is_err and body["count"] == 5) for is_err, body in results)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()

    def test_MCP046_MCP047_no_token_or_traceback_leak(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        raw = mcp_call_raw(c, tok, sid, "get_menu", {"restaurant_id": "R9999"})
        txt = json.dumps(raw)
        assert tok not in txt
        assert "Traceback" not in txt

    def test_MCP048_MCP049_search_size_limits(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        is_err_q, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"query": "x" * 50000}))
        is_err_c, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "x" * 50000}))
        is_err_cu, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"cuisine": "x" * 50000}))
        assert is_err_q is True
        assert is_err_c is True
        assert is_err_cu is True
