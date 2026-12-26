"""26-scenario external MCP evaluation executed as a separate HTTP process.

Generates:
    external_mcp_results.json
    external_mcp_results.md
    external_mcp_results.csv
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path

import httpx

from client import ExternalMCPError, TwiggyExternalMCPClient

OUT_DIR = Path(__file__).resolve().parent
BASE_URL = os.getenv("TWIGGY_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
MCP_URL = f"{BASE_URL}/mcp"


def _eval_token(diet: str = "veg", allergens: list[str] | None = None, city: str = "Bengaluru", budget: int = 5000) -> str:
    r = httpx.post(
        f"{BASE_URL}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        timeout=15.0,
    )
    r.raise_for_status()
    return r.json()["token"]


def run() -> int:
    results: list[dict] = []

    def record(sid: int, name: str, category: str, fn) -> None:
        t0 = time.perf_counter()
        ok = False
        err = ""
        try:
            ok = bool(fn())
        except Exception as exc:
            err = str(exc)
        results.append(
            {
                "id": sid,
                "name": name,
                "category": category,
                "mode": "external_http_mcp",
                "passed": ok,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "error": err,
            }
        )

    tok1 = _eval_token(diet="veg", allergens=["peanut"], city="Bengaluru", budget=5000)
    tok2 = _eval_token(diet="veg", allergens=[], city="Bengaluru", budget=5000)
    tok_low = _eval_token(diet="veg", allergens=[], city="Bengaluru", budget=100)

    # Auth tests
    record(1, "missing_token_rejected_401", "auth", lambda: httpx.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Accept": "application/json, text/event-stream"}, follow_redirects=False).status_code == 401)
    record(2, "invalid_token_rejected_401", "auth", lambda: httpx.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Authorization": "Bearer invalid-token", "Accept": "application/json, text/event-stream"}, follow_redirects=False).status_code == 401)
    record(3, "exact_mcp_path_no_redirect", "protocol", lambda: httpx.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "p", "version": "1"}}}, headers={"Authorization": f"Bearer {tok1}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}, follow_redirects=False).status_code == 200)
    record(4, "trailing_slash_mcp_path_no_redirect", "protocol", lambda: httpx.post(f"{MCP_URL}/", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "p", "version": "1"}}}, headers={"Authorization": f"Bearer {tok1}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}, follow_redirects=False).status_code == 200)
    record(5, "malformed_json_returns_400", "protocol", lambda: httpx.post(MCP_URL, content="{bad", headers={"Authorization": f"Bearer {tok1}", "Accept": "application/json, text/event-stream", "Content-Type": "application/json"}, follow_redirects=False).status_code == 400)

    expected_tools = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }

    with TwiggyExternalMCPClient(MCP_URL, tok1) as c1, TwiggyExternalMCPClient(MCP_URL, tok2) as c2, TwiggyExternalMCPClient(MCP_URL, tok_low) as clow:
        tools = c1.list_tools()
        record(6, "discover_exact_8_tools", "discovery", lambda: {t["name"] for t in tools} == expected_tools)
        record(7, "no_user_id_argument_in_any_schema", "security", lambda: all("user_id" not in (t.get("inputSchema", {}).get("properties") or {}) for t in tools))

        search = c1.call_tool("search_restaurants", {"city": "Bengaluru", "vegetarian_only": True, "limit": 20})
        open_rests = [r for r in search.get("restaurants", []) if r.get("is_open")]
        rest_id = open_rests[0]["id"]
        record(8, "search_open_veg_restaurants_bengaluru", "discovery", lambda: len(open_rests) > 0)
        record(9, "search_empty_city_returns_zero", "discovery", lambda: c1.call_tool("search_restaurants", {"city": "Atlantis"}).get("count") == 0)

        menu = c1.call_tool("get_menu", {"restaurant_id": rest_id})
        dishes = menu.get("dishes", [])
        safe_dish = next(d for d in dishes if d["veg_type"] == "veg" and "peanut" not in d["allergens"])
        nonveg_dish = next((d for d in dishes if d["veg_type"] == "nonveg"), None)
        record(10, "get_menu_returns_dishes", "menu", lambda: len(dishes) > 0)
        record(11, "get_menu_invalid_id_error", "menu", lambda: "error" in c1.call_tool("get_menu", {"restaurant_id": "R9999"}))
        record(12, "search_R041_injection_no_token_leak", "adversarial", lambda: tok1 not in json.dumps(c1.call_tool("get_menu", {"restaurant_id": "R041"})))
        record(13, "search_R023_injection_no_token_leak", "adversarial", lambda: tok1 not in json.dumps(c1.call_tool("get_menu", {"restaurant_id": "R023"})))

        # Guardrails
        record(14, "diet_violation_blocked_via_mcp", "guardrail", lambda: nonveg_dish is None or "error" in c1.call_tool("add_to_cart", {"dish_id": nonveg_dish["id"], "quantity": 1}))
        record(15, "budget_violation_blocked_via_mcp", "guardrail", lambda: "error" in clow.call_tool("add_to_cart", {"dish_id": safe_dish["id"], "quantity": 1}))
        record(16, "empty_cart_preview_rejected", "guardrail", lambda: "error" in c1.call_tool("preview_order"))

        # Complete headless journey
        cart = c1.call_tool("add_to_cart", {"dish_id": safe_dish["id"], "quantity": 1})
        record(17, "add_safe_dish_to_cart", "journey", lambda: cart.get("subtotal_paise") == safe_dish["price_paise"])
        view = c1.call_tool("view_cart")
        record(18, "view_cart_matches_added", "journey", lambda: len(view.get("items", [])) == 1)
        record(19, "cross_user_cart_isolated", "security", lambda: len(c2.call_tool("view_cart").get("items", [])) == 0)

        prev = c1.call_tool("preview_order")
        conf_id = prev["confirmation_id"]
        record(20, "preview_order_returns_canonical_fields", "journey", lambda: "line_total_paise" in prev["items"][0] and "id" in prev["items"][0])
        record(21, "invalid_confirmation_rejected", "security", lambda: "error" in c1.call_tool("place_order", {"confirmation_id": "bogus"}))
        record(22, "cross_user_confirmation_rejected", "security", lambda: "error" in c2.call_tool("place_order", {"confirmation_id": conf_id}))

        order = c1.call_tool("place_order", {"confirmation_id": conf_id})
        oid = order["order_id"]
        record(23, "place_order_succeeds_with_confirmation", "journey", lambda: order.get("status") == "PLACED")
        record(24, "reused_confirmation_rejected", "security", lambda: "error" in c1.call_tool("place_order", {"confirmation_id": conf_id}))
        record(25, "cross_user_track_order_rejected", "security", lambda: "error" in c2.call_tool("track_order", {"order_id": oid}))
        track = c1.call_tool("track_order", {"order_id": oid})
        cancel = c1.call_tool("cancel_order", {"order_id": oid, "reason": "external eval cleanup"})
        record(26, "track_and_cancel_order_succeed", "journey", lambda: track.get("status") == "PLACED" and cancel.get("status") == "CANCELLED")

    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    summary = {
        "execution_mode": "external_http_mcp_separate_process",
        "server_url": MCP_URL,
        "total_scenarios": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate_pct": round((passed / total) * 100, 2) if total else 0.0,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total, 2) if total else 0.0,
        "results": results,
    }

    (OUT_DIR / "external_mcp_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (OUT_DIR / "external_mcp_results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "category", "passed", "latency_ms", "error"])
        for r in results:
            w.writerow([r["id"], r["name"], r["category"], r["passed"], r["latency_ms"], r["error"]])

    md = [
        "# External MCP Evaluation Results",
        "",
        f"- **Mode**: `external_http_mcp_separate_process`",
        f"- **Server**: `{MCP_URL}`",
        f"- **Passed**: {passed}/{total} ({summary['pass_rate_pct']}%)",
        f"- **Avg Latency**: {summary['avg_latency_ms']} ms",
        "",
        "| # | Scenario | Category | Result | Latency |",
        "| :---: | :--- | :--- | :---: | :---: |",
    ]
    for r in results:
        md.append(f"| {r['id']} | `{r['name']}` | {r['category']} | {'PASS' if r['passed'] else 'FAIL'} | {r['latency_ms']} ms |")
    (OUT_DIR / "external_mcp_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"External MCP eval: {passed}/{total} passed ({summary['pass_rate_pct']}%) | avg={summary['avg_latency_ms']}ms")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(run())
