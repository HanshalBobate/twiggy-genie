"""Zero-token Fast-Path local router + SQLite catalog RAG.

Handles clear, structured turns directly through the real MCP tool executor
(preserving 100% of server-side guardrails and authorization) without spending
Groq API quota or risking malformed LLM tool-call JSON.

Returns None whenever a query is complex, ambiguous, contradictory, or
conversational so the orchestrator seamlessly hands off to Groq.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.safety import is_explicit_confirmation, is_high_value_confirmation
from app.agent.tool_executor import MCPToolExecutor
from app.models.restaurant import Dish, Restaurant

_AVAILABLE_RE = re.compile(
    r"^\s*(?:what(?:'s|\s+is)\s+available|show\s+(?:me\s+)?(?:open\s+)?restaurants|list\s+restaurants|open\s+restaurants|restaurants\s+available|kya\s+available\s+hai|available\s+restaurants)\s*[?.!]*\s*$",
    re.IGNORECASE,
)

_VIEW_CART_RE = re.compile(
    r"^\s*(?:show|view|check|what(?:'s|\s+is)\s+in)\s+(?:my\s+)?cart\s*[?.!]*\s*$",
    re.IGNORECASE,
)

_ORDER_FROM_RE = re.compile(
    r"^\s*(?:please\s+)?(?:order|add|get\s+me)\s+(.+?)\s+from\s+(.+?)(?:\s+in\s+([a-zA-Z\s]+?))?\s*[.!]*\s*$",
    re.IGNORECASE,
)

_USUAL_RE = re.compile(
    r"^\s*(?:please\s+)?(?:order|get\s+me)\s+(?:my\s+)?usual\s*[.!]*\s*$",
    re.IGNORECASE,
)


@dataclass
class FastPathResult:
    reply: str
    tool_events: list[dict[str, Any]] = field(default_factory=list)
    cart_updated: bool = False
    preview: dict[str, Any] | None = None
    order_placed: dict[str, Any] | None = None
    new_confirmation_id: str | None = None
    clear_confirmation: bool = False
    route_name: str = "fast_path"


def _rag_resolve_dish(
    db: Session,
    dish_query: str,
    rest_query: str,
    city: str | None,
) -> tuple[Restaurant | None, Dish | None]:
    """Fast local SQLite RAG lookup for exact/fuzzy restaurant + dish match."""
    rest_stmt = select(Restaurant).where(Restaurant.name.ilike(f"%{rest_query.strip()}%"))
    if city:
        city_rests = db.scalars(rest_stmt.where(Restaurant.city.ilike(city.strip()))).all()
    else:
        city_rests = []
    rests = city_rests or db.scalars(rest_stmt).all()
    if not rests:
        return None, None

    # Prefer exact name match, then highest rating
    rests.sort(key=lambda r: (r.name.lower() != rest_query.strip().lower(), -(r.rating or 0.0)))
    for rest in rests:
        dishes = db.scalars(
            select(Dish).where(
                Dish.restaurant_id == rest.id,
                Dish.name.ilike(f"%{dish_query.strip()}%"),
            )
        ).all()
        if dishes:
            dishes.sort(key=lambda d: (d.name.lower() != dish_query.strip().lower(), d.price_paise))
            return rest, dishes[0]
    return rests[0], None


async def _call_and_record(
    executor: MCPToolExecutor,
    events: list[dict[str, Any]],
    tool: str,
    args: dict[str, Any],
    summary: str,
    req_id: int,
) -> dict[str, Any]:
    res = await executor.call_tool(tool, args, req_id=req_id)
    status = "Error" if isinstance(res, dict) and "error" in res else "Success"
    events.append({"tool": tool, "summary": summary, "status": status, "arguments": args, "result": res})
    return res if isinstance(res, dict) else {"result": res}


async def try_fast_path(
    *,
    db: Session,
    executor: MCPToolExecutor,
    user_message: str,
    profile_context: dict[str, Any],
    constraints: dict[str, Any],
    pending_confirmation_id: str | None,
    past_order_memory: dict[str, Any] | None = None,
) -> FastPathResult | None:
    """Attempt zero-token local resolution via real MCP tools. Returns None to fall back to Groq."""
    text = user_message.strip()
    if not text or constraints.get("diet_conflict"):
        return None

    events: list[dict[str, Any]] = []
    city = constraints.get("city") or profile_context.get("city")
    diet = constraints.get("diet") or profile_context.get("diet")

    # 1. Explicit confirmation when a preview confirmation_id is already pending
    if pending_confirmation_id and (is_explicit_confirmation(text) or is_high_value_confirmation(text)):
        high_val = is_high_value_confirmation(text)
        res = await _call_and_record(
            executor,
            events,
            "place_order",
            {"confirmation_id": pending_confirmation_id, "confirm_high_value": high_val},
            "Genie is placing your order...",
            req_id=91,
        )
        if "error" in res:
            return FastPathResult(
                reply=f"I couldn't place your order: **{res['error']}**",
                tool_events=events,
                route_name="fast_path_confirm_error",
            )
        oid = res.get("id") or res.get("order_id")
        eta = res.get("estimated_delivery_minutes")
        return FastPathResult(
            reply=(
                f"Order **#{oid}** is placed! 🎉\n"
                f"- Status: **{res.get('status', 'PLACED')}**\n"
                f"- Total: **₹{(res.get('total_paise', 0) / 100):.2f}**\n"
                + (f"- Estimated delivery: **~{eta} mins** *(simulated)*\n" if eta else "")
            ),
            tool_events=events,
            order_placed=res,
            clear_confirmation=True,
            route_name="fast_path_confirm",
        )

    # 2. View cart
    if _VIEW_CART_RE.match(text):
        res = await _call_and_record(
            executor, events, "view_cart", {}, "Genie is checking your cart...", req_id=92
        )
        items = res.get("items") or []
        if not items:
            return FastPathResult(
                reply="Your cart is currently empty. Ask me what you're craving or click **Order** on a suggestion!",
                tool_events=events,
                route_name="fast_path_view_cart",
            )
        lines = [
            f"- **{it.get('quantity', 1)}× {it.get('dish_name')}** — ₹{(it.get('line_total_paise', 0) / 100):.2f}"
            for it in items
        ]
        sub = (res.get("subtotal_paise", 0) or 0) / 100
        return FastPathResult(
            reply="### Your Cart\n" + "\n".join(lines) + f"\n\n**Subtotal:** ₹{sub:.2f} *(+ ₹40 delivery fee in preview)*",
            tool_events=events,
            route_name="fast_path_view_cart",
        )

    # 3. "What is available" / "Show restaurants"
    if _AVAILABLE_RE.match(text):
        search_args: dict[str, Any] = {"limit": 6}
        if city:
            search_args["city"] = city
        if diet in {"veg", "jain"}:
            search_args["vegetarian_only"] = True
        res = await _call_and_record(
            executor, events, "search_restaurants", search_args, "Genie is searching restaurants...", req_id=93
        )
        rests = [r for r in (res.get("restaurants") or []) if r.get("is_open", True)]
        if not rests:
            return FastPathResult(
                reply=f"No open restaurants matched your current filters{f' in **{city}**' if city else ''} right now.",
                tool_events=events,
                route_name="fast_path_available",
            )
        lines = []
        for r in rests[:6]:
            veg_tag = " · Pure Veg" if r.get("is_vegetarian_only") else (" · Veg options" if r.get("has_vegetarian_options") else "")
            eta = r.get("estimated_delivery_minutes")
            eta_str = f" · ~{eta} min" if eta else ""
            lines.append(
                f"- **{r.get('name')}** ({r.get('cuisine')}) — ⭐ {r.get('rating')}{eta_str}{veg_tag}"
            )
        heading = f"### Open Restaurants{f' in {city}' if city else ''}"
        return FastPathResult(
            reply=heading + "\n" + "\n".join(lines) + "\n\nAsk me to check any menu or say *\"Order <dish> from <restaurant>\"*!",
            tool_events=events,
            route_name="fast_path_available",
        )

    # 4. "Order my usual" (uses real DB past_order_memory)
    if _USUAL_RE.match(text) and past_order_memory and past_order_memory.get("frequently_ordered_dishes"):
        top_dish = past_order_memory["frequently_ordered_dishes"][0]["dish_name"]
        fav_rests = past_order_memory.get("favorite_restaurants") or []
        rest_name = None
        if fav_rests:
            r_obj = db.get(Restaurant, fav_rests[0]["restaurant_id"])
            rest_name = r_obj.name if r_obj else None
        if rest_name:
            text = f"Order {top_dish} from {rest_name}"
        else:
            return None

    # 5. "Order <Dish> from <Restaurant>[ in <City>]" (contextual suggestion clicks & direct orders!)
    m_order = _ORDER_FROM_RE.match(text)
    if m_order:
        dish_q, rest_q, city_q = m_order.group(1), m_order.group(2), m_order.group(3)
        target_city = (city_q or "").strip() or city
        rest, dish = _rag_resolve_dish(db, dish_q, rest_q, target_city)
        if rest is None:
            return FastPathResult(
                reply=f"I couldn't find a restaurant matching **{rest_q.strip()}** in the catalog{f' ({target_city})' if target_city else ''}.",
                tool_events=events,
                route_name="fast_path_order_miss",
            )
        if dish is None:
            menu_res = await _call_and_record(
                executor, events, "get_menu", {"restaurant_id": rest.id}, "Genie is checking the menu...", req_id=94
            )
            dishes_sample = [d.get("name") for d in (menu_res.get("dishes") or [])[:5]]
            sample_txt = "\n".join(f"- **{n}**" for n in dishes_sample) if dishes_sample else "- No dishes found."
            return FastPathResult(
                reply=f"I found **{rest.name}** ({rest.city}), but couldn't match **{dish_q.strip()}**. Available options include:\n{sample_txt}",
                tool_events=events,
                route_name="fast_path_dish_miss",
            )

        await _call_and_record(
            executor, events, "get_menu", {"restaurant_id": rest.id}, "Genie is checking the menu...", req_id=95
        )
        add_res = await _call_and_record(
            executor,
            events,
            "add_to_cart",
            {"dish_id": dish.id, "quantity": 1},
            "Genie is adding your selection...",
            req_id=96,
        )
        if "error" in add_res:
            return FastPathResult(
                reply=f"I couldn't add **{dish.name}** from **{rest.name}**: **{add_res['error']}**",
                tool_events=events,
                route_name="fast_path_guardrail_block",
            )

        prev_res = await _call_and_record(
            executor, events, "preview_order", {}, "Genie is preparing your order preview...", req_id=97
        )
        if "error" in prev_res:
            return FastPathResult(
                reply=f"Added **{dish.name}** from **{rest.name}** to your cart, but preview returned: **{prev_res['error']}**",
                tool_events=events,
                cart_updated=True,
                route_name="fast_path_preview_error",
            )

        sub = (prev_res.get("subtotal_paise", 0) or 0) / 100
        fee = (prev_res.get("delivery_fee_paise", 0) or 0) / 100
        tot = (prev_res.get("total_paise", 0) or 0) / 100
        eta = prev_res.get("estimated_delivery_minutes")
        return FastPathResult(
            reply=(
                f"### Ready to confirm!\n"
                f"- **1× {dish.name}** from **{rest.name}** ({rest.city})\n"
                f"- Subtotal: **₹{sub:.2f}**\n"
                f"- Delivery fee: **₹{fee:.2f}**\n"
                f"- Total: **₹{tot:.2f}**\n"
                f"- Estimated delivery: **~{eta} mins** *(simulated)*\n\n"
                f"Reply **yes** or click **Confirm order** to place it."
            ),
            tool_events=events,
            cart_updated=True,
            preview=prev_res,
            new_confirmation_id=prev_res.get("confirmation_id"),
            route_name="fast_path_order_preview",
        )

    return None
