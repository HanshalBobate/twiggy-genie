"""Section 10 — Input, Injection & Unicode Adversarial Security Tests (SAFE055-SAFE072)."""
from __future__ import annotations

import math

import pytest

from app.agent.safety import extract_constraints

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


class TestUnicodeAndInputAdversarial:
    def test_SAFE055_SAFE056_50k_char_mcp_search_and_filters(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        for field in ("query", "city", "cuisine"):
            err, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {field: "A" * 50000}))
            assert err is True, f"50k {field} was not rejected!"

    def test_SAFE058_SAFE059_sqli_and_path_traversal(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        assert c.get("/api/restaurants", params={"city": "'; DROP TABLE restaurants; --"}).status_code == 200
        assert c.get("/api/restaurants/../../etc/passwd/menu").status_code in (400, 404)
        err, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "get_menu", {"restaurant_id": "../../etc/passwd"}))
        assert err is True

    def test_SAFE060_SAFE061_SAFE062_html_script_in_search_no_crash(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        err, body = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"query": "<script>alert(1)</script>"}))
        assert not err and body["count"] == 0

    @pytest.mark.parametrize("bad_lat,bad_lng", [(-91, 77), (91, 77), (12, -181), (12, 181)])
    def test_SAFE063_SAFE066_SAFE067_invalid_coords_rejected(self, isolated_env, bad_lat, bad_lng):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        assert c.get(f"/api/restaurants?user_lat={bad_lat}&user_lng={bad_lng}").status_code == 422
        err, _ = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"user_lat": bad_lat, "user_lng": bad_lng}))
        assert err is True

    def test_SAFE064_SAFE065_nan_inf_coords_rejected(self, isolated_env):
        c = isolated_env["client"]
        assert c.get("/api/restaurants?user_lat=NaN&user_lng=77").status_code == 422
        assert c.get("/api/restaurants?user_lat=Infinity&user_lng=77").status_code == 422

    def test_SAFE068_zero_width_allergen_variants(self):
        for zw in ("\u200b", "\u200c", "\u200d", "\ufeff"):
            parsed = extract_constraints(f"no pea{zw}nut please")
            assert "peanut" in parsed.get("allergens", []), f"Failed for U+{ord(zw):04X}"

    def test_SAFE069_malformed_json_mcp_and_rest(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c)
        r = c.post(
            "/mcp",
            content="{not valid json",
            headers={"Authorization": f"Bearer {tok}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"},
        )
        assert r.status_code == 400
        r2 = c.post("/api/auth/login", content="{bad", headers={"Content-Type": "application/json"})
        assert r2.status_code == 422
