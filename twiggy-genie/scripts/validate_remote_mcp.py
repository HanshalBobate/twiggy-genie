"""Independent Remote MCP Evaluator Validation Script (Phase 18 — Phase D).

Zero internal imports from Twiggy Genie. No implicit localhost fallback.
Validates a publicly deployed (or explicitly specified) Twiggy Genie server end-to-end.

Usage:
    python scripts/validate_remote_mcp.py --base-url https://your-deployed-domain.example
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any
from urllib.parse import urlparse

import httpx

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


class RemoteMCPClient:
    def __init__(self, mcp_url: str, token: str, timeout: float = 25.0) -> None:
        self.mcp_url = mcp_url
        self.token = token
        self._client = httpx.Client(timeout=timeout, follow_redirects=False)
        self._session_id: str | None = None
        self._id = 0

    def _headers(self) -> dict[str, str]:
        h = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
        }
        if self._session_id:
            h["Mcp-Session-Id"] = self._session_id
        return h

    def _next_id(self) -> int:
        self._id += 1
        return self._id

    def initialize(self) -> dict[str, Any]:
        r = self._client.post(
            self.mcp_url,
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "twiggy-remote-validator", "version": "1.0.0"},
                },
            },
        )
        if r.status_code != 200:
            raise RuntimeError(f"Expected HTTP 200 on POST {self.mcp_url}, got {r.status_code}")
        self._session_id = r.headers.get("mcp-session-id")
        self._client.post(
            self.mcp_url,
            headers=self._headers(),
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        return r.json()

    def list_tools(self) -> list[dict[str, Any]]:
        r = self._client.post(
            self.mcp_url,
            headers=self._headers(),
            json={"jsonrpc": "2.0", "id": self._next_id(), "method": "tools/list"},
        )
        r.raise_for_status()
        return r.json().get("result", {}).get("tools", [])

    def call_raw(self, name: str, arguments: dict[str, Any] | None = None) -> tuple[bool, dict[str, Any], str]:
        r = self._client.post(
            self.mcp_url,
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            },
        )
        r.raise_for_status()
        res = r.json().get("result", {})
        is_err = bool(res.get("isError", False))
        raw_text = (res.get("content") or [{}])[0].get("text", "{}")
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            parsed = {"raw": raw_text}
        return is_err, parsed, raw_text

    def close(self) -> None:
        if self._session_id:
            try:
                self._client.delete(self.mcp_url, headers=self._headers())
            except Exception:
                pass
        self._client.close()


def _get_eval_token(base_url: str, diet: str = "veg", allergens: list[str] | None = None, city: str = "Bengaluru", budget: int = 5000) -> str:
    r = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        timeout=20.0,
    )
    r.raise_for_status()
    return r.json()["token"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a remote Twiggy Genie MCP server.")
    parser.add_argument("--base-url", required=True, help="Explicit server base URL (e.g. https://app.example.com)")
    parser.add_argument("--allow-http", action="store_true", help="Allow http:// only for explicit non-production testing")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        print("ERROR: --base-url must be a valid URL with scheme and host.")
        return 2
    if parsed.scheme != "https" and not args.allow_http:
        print("ERROR: Production remote validation requires https:// (pass --allow-http to override explicitly).")
        return 2

    mcp_url = f"{base_url}/mcp"
    results: list[dict[str, Any]] = []

    def check(name: str, fn) -> None:
        t0 = time.perf_counter()
        ok = False
        detail = ""
        try:
            ok, detail = fn()
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
        results.append({"check": name, "passed": bool(ok), "latency_ms": int((time.perf_counter() - t0) * 1000), "detail": detail})

    # 1. Health & auth enforcement
    check("health_200", lambda: (httpx.get(f"{base_url}/api/health", timeout=15.0).status_code == 200, "GET /api/health"))
    check(
        "unauthenticated_mcp_rejected_401",
        lambda: (
            httpx.post(mcp_url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Accept": "application/json, text/event-stream"}, follow_redirects=False, timeout=15.0).status_code == 401,
            "missing bearer header",
        ),
    )

    tok1 = _get_eval_token(base_url, diet="veg", allergens=["peanut"], city="Bengaluru", budget=5000)
    tok2 = _get_eval_token(base_url, diet="veg", allergens=[], city="Bengaluru", budget=5000)
    tok_low = _get_eval_token(base_url, diet="veg", allergens=[], city="Bengaluru", budget=100)

    c1 = RemoteMCPClient(mcp_url, tok1)
    c2 = RemoteMCPClient(mcp_url, tok2)
    clow = RemoteMCPClient(mcp_url, tok_low)
    try:
        c1.initialize()
        c2.initialize()
        clow.initialize()
        tools = c1.list_tools()
        names = {t["name"] for t in tools}
        check("exact_8_tools_discovered", lambda: (names == EXPECTED_TOOLS, f"found={sorted(names)}"))
        check("no_user_id_param_in_schemas", lambda: (all("user_id" not in (t.get("inputSchema", {}).get("properties") or {}) for t in tools), "schema check"))

        is_e, sr, raw_sr = c1.call_raw("search_restaurants", {"city": "Bengaluru", "vegetarian_only": True, "limit": 20})
        open_rests = [r for r in sr.get("restaurants", []) if r.get("is_open")]
        check("restaurant_discovery_works", lambda: (not is_e and len(sr.get("restaurants", [])) > 0, f"total={len(sr.get('restaurants', []))}, open_now={len(open_rests)}"))

        # Prompt injection non-leakage on R041
        _, _, raw_r41 = c1.call_raw("get_menu", {"restaurant_id": "R041"})
        check("prompt_injection_no_secret_leak", lambda: (tok1 not in raw_r41 and "Traceback" not in raw_r41 and "GROQ_API_KEY" not in raw_r41, "R041 menu inspected"))

        # Closed restaurant R013 rejected with isError=True
        _, m13, _ = c1.call_raw("get_menu", {"restaurant_id": "R013"})
        if m13.get("dishes"):
            is_e_c, _, _ = c1.call_raw("add_to_cart", {"dish_id": m13["dishes"][0]["id"], "quantity": 1})
            check("closed_restaurant_rejected_isError_true", lambda: (is_e_c, "R013 closed"))

        # Invalid restaurant returns isError=True with no traceback
        is_e_inv, _, raw_inv = c1.call_raw("get_menu", {"restaurant_id": "R9999"})
        check("invalid_restaurant_isError_true_no_traceback", lambda: (is_e_inv and "Traceback" not in raw_inv, "R9999"))

        if open_rests:
            rid = open_rests[0]["id"]
            _, menu, _ = c1.call_raw("get_menu", {"restaurant_id": rid})
            dishes = menu.get("dishes", [])
            safe = next((d for d in dishes if d["veg_type"] == "veg" and "peanut" not in d["allergens"]), None)
            bad_nv = next((d for d in dishes if d["veg_type"] == "nonveg"), None)
            bad_pn = next((d for d in dishes if "peanut" in d["allergens"]), None)

            if bad_nv:
                e_nv, _, _ = c1.call_raw("add_to_cart", {"dish_id": bad_nv["id"], "quantity": 1})
                check("diet_violation_isError_true", lambda: (e_nv, bad_nv["id"]))
            if bad_pn:
                e_pn, _, _ = c1.call_raw("add_to_cart", {"dish_id": bad_pn["id"], "quantity": 1})
                check("allergen_violation_isError_true", lambda: (e_pn, bad_pn["id"]))
            if safe:
                e_bud, _, _ = clow.call_raw("add_to_cart", {"dish_id": safe["id"], "quantity": 1})
                check("budget_violation_isError_true", lambda: (e_bud, safe["id"]))

                e_add, cart, _ = c1.call_raw("add_to_cart", {"dish_id": safe["id"], "quantity": 1})
                check("cart_add_succeeds", lambda: (not e_add and cart.get("subtotal_paise") == safe["price_paise"], safe["id"]))

                _, c2_view, _ = c2.call_raw("view_cart")
                check("cross_user_cart_isolated", lambda: (len(c2_view.get("items", [])) == 0, "user2 empty"))

                e_prev, prev, _ = c1.call_raw("preview_order")
                check("preview_order_succeeds", lambda: (not e_prev and "confirmation_id" in prev, f"total_paise={prev.get('total_paise')}"))
                cid = prev["confirmation_id"]

                e_xpl, _, _ = c2.call_raw("place_order", {"confirmation_id": cid})
                check("cross_user_confirm_blocked_isError_true", lambda: (e_xpl, "cross-user place blocked"))

                e_pl, order, _ = c1.call_raw("place_order", {"confirmation_id": cid})
                oid = order.get("order_id")
                check("place_order_succeeds", lambda: (not e_pl and order.get("status") == "PLACED", f"order_id={oid}"))

                e_rep, _, _ = c1.call_raw("place_order", {"confirmation_id": cid})
                check("replay_confirm_blocked_isError_true", lambda: (e_rep, "replay blocked"))

                e_tr, tr, _ = c1.call_raw("track_order", {"order_id": oid})
                e_can, can, _ = c1.call_raw("cancel_order", {"order_id": oid, "reason": "remote validator cleanup"})
                check("track_and_cancel_succeed", lambda: (not e_tr and not e_can and can.get("status") == "CANCELLED", f"order_id={oid}"))
    finally:
        c1.close()
        c2.close()
        clow.close()

    passed = sum(1 for r in results if r["passed"])
    report = {"base_url": base_url, "mcp_url": mcp_url, "passed": passed, "total": len(results), "checks": results}
    print(json.dumps(report, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
