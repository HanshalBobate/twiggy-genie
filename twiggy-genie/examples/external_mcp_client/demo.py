"""Headless terminal demo for the independent Twiggy Genie MCP client.

Usage:
    python demo.py --dry-run   # stops safely after preview_order
    python demo.py             # prompts for explicit confirmation before place_order
"""
from __future__ import annotations

import argparse
import os

import httpx

from client import TwiggyExternalMCPClient


def obtain_eval_token(base_url: str, city: str = "Bengaluru") -> str:
    resp = httpx.post(
        f"{base_url.rstrip('/')}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": city, "budget": 500},
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()["token"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Twiggy Genie Headless MCP Demo")
    parser.add_argument("--base-url", default=os.getenv("TWIGGY_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--city", default="Bengaluru")
    parser.add_argument("--dry-run", action="store_true", help="Stop after preview_order")
    args = parser.parse_args()

    token = os.getenv("TWIGGY_TOKEN") or obtain_eval_token(args.base_url, city=args.city)
    mcp_url = f"{args.base_url.rstrip('/')}/mcp"

    with TwiggyExternalMCPClient(server_url=mcp_url, bearer_token=token) as mcp:
        tools = mcp.list_tools()
        print(f"[1] Connected to {mcp_url} — discovered {len(tools)} tools:")
        print("   ", [t["name"] for t in tools])

        search = mcp.call_tool("search_restaurants", {"city": args.city, "vegetarian_only": True, "limit": 5})
        open_rests = [r for r in search.get("restaurants", []) if r.get("is_open")]
        if not open_rests:
            print("No open restaurants found.")
            return 1
        rest = open_rests[0]
        print(f"[2] Selected open restaurant: {rest['id']} — {rest['name']}")

        menu = mcp.call_tool("get_menu", {"restaurant_id": rest["id"]})
        safe_dish = next(
            (d for d in menu.get("dishes", []) if d.get("veg_type") == "veg" and "peanut" not in d.get("allergens", [])),
            None,
        )
        if not safe_dish:
            print("No compatible safe dish found.")
            return 1
        print(f"[3] Selected safe dish: {safe_dish['id']} — {safe_dish['name']} (₹{safe_dish['price_paise']/100:.2f})")

        cart = mcp.call_tool("add_to_cart", {"dish_id": safe_dish["id"], "quantity": 1})
        if "error" in cart:
            print(f"[!] add_to_cart rejected: {cart['error']}")
            return 1
        print(f"[4] Added to cart — subtotal: ₹{cart['subtotal_paise']/100:.2f}")

        view = mcp.call_tool("view_cart")
        print(f"[5] Verified cart — {len(view['items'])} item(s)")

        preview = mcp.call_tool("preview_order")
        if "error" in preview:
            print(f"[!] preview_order rejected: {preview['error']}")
            return 1
        print(
            f"[6] Order preview ready — total: ₹{preview['total_paise']/100:.2f}, "
            f"ETA: ~{preview['estimated_delivery_minutes']} mins"
        )

        if args.dry_run:
            print("[7] Dry-run enabled — stopping before place_order.")
            return 0

        ans = input("Type 'CONFIRM' to place this order: ").strip()
        if ans != "CONFIRM":
            print("Order not placed (confirmation declined).")
            return 0

        order = mcp.call_tool("place_order", {"confirmation_id": preview["confirmation_id"]})
        print(f"[7] Order placed: #{order['order_id']} ({order['status']})")
        track = mcp.call_tool("track_order", {"order_id": order["order_id"]})
        print(f"[8] Tracking status: {track['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
