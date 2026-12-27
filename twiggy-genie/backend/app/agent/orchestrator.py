import asyncio
import json
import logging
import random
import time
from collections.abc import AsyncGenerator
from typing import Any

from groq import AsyncGroq, BadRequestError, RateLimitError
from sqlalchemy.orm import Session

from app.agent.fast_path import try_fast_path
from app.agent.groq_pool import get_global_groq_pool
from app.agent.prompts import build_system_prompt
from app.agent.safety import (
    extract_constraints,
    is_explicit_confirmation,
    is_high_value_confirmation,
    parse_target_quantity,
)
from app.agent.schemas import ChatResponse, ToolTraceItem, UsageMetrics
from app.agent.tool_executor import MCPClientError, MCPToolExecutor
from app.config import settings
from app.intelligence.preferences import build_preference_insights
from app.intelligence.understanding import understand_message
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.observability.collector import TraceCollector

logger = logging.getLogger(__name__)

TOOL_ACTION_LABELS = {
    "search_restaurants": "Genie is searching restaurants...",
    "get_menu": "Genie is checking the menu...",
    "add_to_cart": "Genie is adding your selection...",
    "view_cart": "Genie is checking your cart...",
    "preview_order": "Genie is preparing your order preview...",
    "place_order": "Genie is placing your order...",
    "track_order": "Genie is tracking your order...",
    "cancel_order": "Genie is cancelling your order...",
}


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _estimate_cost_usd(prompt_tokens: int, completion_tokens: int) -> float | None:
    if (
        settings.groq_input_price_per_1m is None
        or settings.groq_output_price_per_1m is None
    ):
        return None
    cost = (
        (prompt_tokens / 1_000_000) * settings.groq_input_price_per_1m
        + (completion_tokens / 1_000_000) * settings.groq_output_price_per_1m
    )
    return round(cost, 6)


def _compact_tool_result_for_llm(tool_name: str, result: dict[str, Any], profile: dict[str, Any] | None) -> dict[str, Any]:
    """Shrink bulky MCP payloads sent to the LLM to stay well inside Groq TPM limits."""
    if "error" in result:
        return result
    if tool_name == "search_restaurants":
        rests = []
        for r in (result.get("restaurants") or [])[:6]:
            if not r.get("is_open", True):
                continue
            rests.append(
                {
                    "id": r.get("id"),
                    "name": r.get("name"),
                    "city": r.get("city"),
                    "cuisine": r.get("cuisine"),
                    "rating": r.get("rating"),
                    "price_band": r.get("price_band"),
                    "is_open": r.get("is_open"),
                    "has_vegetarian_options": r.get("has_vegetarian_options"),
                    "is_vegetarian_only": r.get("is_vegetarian_only"),
                    "eta_min": r.get("estimated_delivery_minutes"),
                    "eta_is_simulated": True,
                }
            )
        return {"restaurants": rests, "count": len(rests)}
    if tool_name == "get_menu":
        rest = result.get("restaurant") or {}
        diet = (profile or {}).get("diet")
        user_allergens = {str(a).lower() for a in ((profile or {}).get("allergens") or [])}
        dishes = list(result.get("dishes") or [])
        def _is_safe(d: dict[str, Any]) -> bool:
            if diet == "veg" and d.get("veg_type") != "veg":
                return False
            if diet == "jain" and not d.get("jain_friendly"):
                return False
            if diet == "eggetarian" and d.get("veg_type") not in {"veg", "egg"}:
                return False
            da = {str(a).lower() for a in (d.get("allergens") or [])}
            return not (user_allergens & da)
        safe_first = [d for d in dishes if _is_safe(d)] + [d for d in dishes if not _is_safe(d)]
        compact_dishes = [
            {
                "id": d.get("id"),
                "name": d.get("name"),
                "veg": d.get("veg_type"),
                "jain": d.get("jain_friendly"),
                "spice": d.get("spice_level"),
                "allergens": d.get("allergens"),
                "price_paise": d.get("price_paise"),
                "prep_min": d.get("prep_minutes"),
            }
            for d in safe_first[:10]
        ]
        return {
            "restaurant": {
                "id": rest.get("id"),
                "name": rest.get("name"),
                "city": rest.get("city"),
                "is_open": rest.get("is_open"),
                "has_vegetarian_options": rest.get("has_vegetarian_options"),
                "is_vegetarian_only": rest.get("is_vegetarian_only"),
            },
            "dishes": compact_dishes,
            "total_dishes": len(dishes),
        }
    return result


async def _call_groq_with_retry(groq: AsyncGroq, **kwargs: Any):
    max_retries = max(0, settings.groq_max_retries)
    tool_json_retries_left = 2
    rl_attempts = 0
    current_kwargs = dict(kwargs)
    while True:
        try:
            return await groq.chat.completions.create(**current_kwargs)
        except RateLimitError as exc:
            if rl_attempts >= max_retries:
                raise
            rl_attempts += 1
            retry_after = None
            resp = getattr(exc, "response", None)
            if resp is not None:
                raw = resp.headers.get("retry-after")
                if raw:
                    try:
                        retry_after = float(raw)
                    except ValueError:
                        retry_after = None
            if retry_after is not None and retry_after > 10.0:
                logger.warning(
                    "Groq 429 Retry-After %.1fs exceeds max bounded wait (10s); failing fast (likely TPD quota).",
                    retry_after,
                )
                raise
            delay = (
                retry_after
                if retry_after is not None
                else min(8.0, (2 ** (rl_attempts - 1)) * 0.8 + random.uniform(0.1, 0.4))
            )
            logger.warning(
                "Groq 429 rate limit; retrying in %.2fs (attempt %d/%d)",
                delay,
                rl_attempts,
                max_retries,
            )
            await asyncio.sleep(delay)
        except BadRequestError as exc:
            body_text = str(exc)
            if "tool_use_failed" in body_text and tool_json_retries_left > 0:
                tool_json_retries_left -= 1
                logger.warning(
                    "Groq 400 tool_use_failed (malformed tool JSON); retrying with strict JSON hint (%d left)",
                    tool_json_retries_left,
                )
                msgs = list(current_kwargs.get("messages") or [])
                msgs.append(
                    {
                        "role": "system",
                        "content": (
                            "Your previous tool call failed JSON validation. "
                            "Emit strictly valid JSON arguments matching the exact tool schema "
                            "(numbers unquoted, no trailing commas or stray quotes)."
                        ),
                    }
                )
                current_kwargs["messages"] = msgs
                current_kwargs["temperature"] = 0.0
                continue
            raise


def _classify_guardrail_category(err_text: str) -> str:
    low = err_text.lower()
    if "allergen" in low:
        return "allergen"
    if "dietary" in low or "jain" in low:
        return "diet"
    if "budget" in low:
        return "budget"
    if "high-value" in low:
        return "high_value"
    if "confirmation" in low:
        return "confirmation"
    return "other"


def _check_place_order_authorization(
    user_message: str,
    pending_total_paise: int | None,
    pending_confirmation_id: str | None = "present",
) -> tuple[bool, bool, str | None]:
    if not pending_confirmation_id:
        return (
            False,
            False,
            "Order placement blocked: no active order preview confirmation exists. Call preview_order first.",
        )
    is_high_value = (
        pending_total_paise is not None
        and pending_total_paise > settings.high_value_order_threshold_paise
    )
    if is_high_value:
        if not is_high_value_confirmation(user_message):
            return (
                False,
                False,
                (
                    f"High-value order confirmation required: this order totals "
                    f"₹{pending_total_paise / 100:.2f} (exceeds ₹2,000). "
                    "Please reply with 'Confirm high-value order' to approve."
                ),
            )
        return True, True, None

    if not is_explicit_confirmation(user_message):
        return (
            False,
            False,
            (
                "Order placement blocked: explicit affirmative confirmation "
                "from the user is required before calling place_order."
            ),
        )
    return True, False, None


def _compress_older_history(older_messages: list[ChatMessage], *, max_chars: int = 700) -> str:
    """Deterministically compress older chat turns into a compact context note.

    Avoids sending full verbatim transcripts on long chats (saving tokens while
    preserving dishes, restaurants, prices, and user decisions).
    """
    if not older_messages:
        return ""
    bullets: list[str] = []
    for msg in older_messages:
        role_tag = "U" if msg.role == "user" else "G"
        text = " ".join((msg.content or "").split())
        if not text:
            continue
        limit = 110 if msg.role == "user" else 140
        snippet = text if len(text) <= limit else f"{text[:limit - 1].rstrip()}…"
        bullets.append(f"{role_tag}: {snippet}")

    if not bullets:
        return ""

    # Keep the most informative tail if the compressed bullets exceed max_chars
    selected: list[str] = []
    total_len = 0
    for line in reversed(bullets):
        if total_len + len(line) + 1 > max_chars and selected:
            break
        selected.append(line)
        total_len += len(line) + 1
    selected.reverse()
    dropped = len(bullets) - len(selected)
    header = (
        f"Compressed earlier conversation ({dropped} older turns omitted, {len(selected)} summarized):"
        if dropped > 0
        else f"Compressed earlier conversation ({len(selected)} turns):"
    )
    return header + "\n" + "\n".join(f"- {b}" for b in selected)


class GenieOrchestrator:
    def __init__(self, groq_client: AsyncGroq | None = None) -> None:
        self.groq_client = groq_client

    def _get_groq_pool(self):
        keys = settings.get_groq_api_keys()
        if not keys:
            raise RuntimeError("GROQ_API_KEY or GROQ_API_KEYS is not configured.")
        return get_global_groq_pool(
            keys,
            timeout_seconds=settings.groq_timeout_seconds,
            cooldown_seconds=settings.groq_key_cooldown_seconds,
        )

    def _get_groq(self) -> AsyncGroq:
        if self.groq_client is not None:
            return self.groq_client
        keys = settings.get_groq_api_keys()
        if not keys:
            raise RuntimeError("GROQ_API_KEY or GROQ_API_KEYS is not configured.")
        return AsyncGroq(
            api_key=keys[0],
            timeout=settings.groq_timeout_seconds,
        )

    async def run_turn_events(
        self,
        db: Session,
        session: ChatSession,
        user_message: str,
        executor: MCPToolExecutor,
    ) -> AsyncGenerator[tuple[str, dict[str, Any]], None]:
        start_time = time.perf_counter()
        tracer = TraceCollector(
            db=db,
            session_id=session.id,
            user_id=session.user_id,
            model=settings.groq_model,
        )
        tracer.start()
        executor.trace_id = tracer.trace_id
        tracer.record(
            "request_received",
            metadata={"message_length": len(user_message)},
        )

        understanding = understand_message(user_message, session.constraints)
        constraints = understanding.session_context
        session.constraints = constraints
        tracer.record(
            "intelligence_extracted",
            metadata={
                "explicit_constraints": understanding.explicit_constraints,
                "confidence": understanding.confidence,
                "clarification_needed": understanding.clarification_needed,
            },
        )

        db.add(ChatMessage(session_id=session.id, role="user", content=user_message))
        db.commit()

        ttfe_ms = int((time.perf_counter() - start_time) * 1000)
        yield ("message_start", {"session_id": session.id, "trace_id": tracer.trace_id})

        traces: list[ToolTraceItem] = []
        latest_cart: dict[str, Any] | None = None
        confirmation_required = False
        prompt_tokens = 0
        completion_tokens = 0
        model_latency_ms = 0
        mcp_latency_ms = 0
        tool_call_count = 0
        tool_failure_count = 0
        guardrail_block_count = 0
        seen_tool_calls: dict[str, dict[str, Any]] = {}
        ttft_ms: int | None = None
        turn_status = "success"
        reply_parts: list[str] = []
        last_open_search_result: dict[str, Any] | None = None

        try:
            try:
                tools = await executor.list_tools_for_groq()
            except MCPClientError as exc:
                turn_status = "error"
                err_reply = f"I could not connect to the ordering service: {exc}"
                tracer.record("tool_execution_failed", status="error", metadata={"reason": str(exc)})
                yield ("error", {"detail": err_reply})
                ttft_ms = int((time.perf_counter() - start_time) * 1000)
                yield ("text_delta", {"delta": err_reply})
                db.add(ChatMessage(session_id=session.id, role="assistant", content=err_reply))
                db.commit()
                resp = ChatResponse(
                    session_id=session.id,
                    reply=err_reply,
                    constraints=constraints,
                )
                yield ("message_complete", resp.model_dump())
                return

            user_obj = db.get(User, session.user_id)
            profile_context: dict[str, Any] = {}
            past_order_memory: dict[str, Any] | None = None
            if user_obj:
                if user_obj.profile:
                    p = user_obj.profile
                    profile_context = {
                        "diet": p.diet,
                        "allergens": p.allergens or [],
                        "city": p.city,
                        "budget_inr": round(p.budget_paise / 100, 2) if p.budget_paise is not None else None,
                        "address": getattr(p, "address", None),
                    }
                try:
                    insights = build_preference_insights(db, user_obj)
                    if insights.get("evidence_order_count", 0) > 0:
                        past_order_memory = insights
                except Exception:
                    past_order_memory = None
            # Refresh current cart state via MCP view_cart (only when advertised) so prompt & target-qty reconciliation are exact
            cart_items_snapshot: list[dict[str, Any]] = []
            if any(t.get("function", {}).get("name") == "view_cart" for t in tools):
                try:
                    vc = await executor.call_tool("view_cart", {}, req_id=50)
                    if isinstance(vc, dict) and "items" in vc:
                        cart_items_snapshot = vc["items"]
                        latest_cart = vc
                except Exception:
                    cart_items_snapshot = []

            all_msgs = list(session.messages)
            recent_window = 6
            older_msgs = all_msgs[:-recent_window] if len(all_msgs) > recent_window else []
            recent_msgs = all_msgs[-recent_window:]
            compressed_summary = _compress_older_history(older_msgs)
            history_msgs = [
                {"role": m.role, "content": m.content}
                for m in recent_msgs
            ]
            tracer.record(
                "context_loaded",
                metadata={
                    "history_total": len(all_msgs),
                    "history_recent_count": len(history_msgs),
                    "history_compressed_count": len(older_msgs),
                    "compressed_chars": len(compressed_summary),
                    "constraints": constraints,
                },
            )
            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": build_system_prompt(
                        constraints,
                        session.pending_confirmation_id,
                        profile_context=profile_context,
                        cart_items=cart_items_snapshot,
                        past_order_memory=past_order_memory,
                    ),
                },
                *(
                    [{"role": "system", "content": compressed_summary}]
                    if compressed_summary
                    else []
                ),
                *history_msgs,
            ]

            try:
                groq_pool = self._get_groq_pool() if self.groq_client is None else None
                groq = self.groq_client

                # Zero-token Fast-Path local router + SQLite RAG (runtime only; skips when mock groq_client is injected)
                if groq_pool is not None:
                    fp = await try_fast_path(
                        db=db,
                        executor=executor,
                        user_message=user_message,
                        profile_context=profile_context,
                        constraints=constraints,
                        pending_confirmation_id=session.pending_confirmation_id,
                        past_order_memory=past_order_memory,
                    )
                    if fp is not None:
                        tracer.record(
                            "fast_path_handled",
                            status="ok",
                            metadata={"route": fp.route_name, "tool_calls": len(fp.tool_events)},
                        )
                        for ev in fp.tool_events:
                            tool_call_count += 1
                            if ev["status"] == "Error":
                                tool_failure_count += 1
                            yield ("tool_call_start", {"tool": ev["tool"], "summary": ev["summary"]})
                            yield (
                                "tool_call_result",
                                {"tool": ev["tool"], "status": ev["status"], "result": ev["result"]},
                            )
                            traces.append(
                                ToolTraceItem(
                                    tool=ev["tool"],
                                    status=ev["status"],
                                    summary=ev["summary"],
                                    arguments=ev.get("arguments") or {},
                                    result=ev["result"],
                                )
                            )
                        if fp.cart_updated:
                            yield ("cart_updated", {})
                        if fp.preview:
                            confirmation_required = True
                            if fp.new_confirmation_id:
                                session.pending_confirmation_id = fp.new_confirmation_id
                            yield ("confirmation_required", {"preview": fp.preview})
                        if fp.clear_confirmation:
                            session.pending_confirmation_id = None
                        if fp.order_placed:
                            yield ("order_placed", {"order": fp.order_placed})
                        ttft_ms = int((time.perf_counter() - start_time) * 1000)
                        yield ("text_delta", {"delta": fp.reply})
                        db.add(ChatMessage(session_id=session.id, role="assistant", content=fp.reply))
                        db.commit()
                        resp = ChatResponse(
                            session_id=session.id,
                            reply=fp.reply,
                            constraints=constraints,
                            tool_traces=traces,
                            confirmation_required=confirmation_required,
                        )
                        yield ("message_complete", resp.model_dump())
                        return

                target_qty = parse_target_quantity(user_message)
                search_calls_this_turn = 0
                search_cap_recorded = False
                last_open_search_result: dict[str, Any] | None = None
                active_tools = list(tools)
                for iteration in range(settings.agent_max_iterations):
                    # True tool-call cap: remove search_restaurants from tool definitions after 2 searches
                    if search_calls_this_turn >= 2:
                        new_active = [
                            t for t in active_tools
                            if t.get("function", {}).get("name") != "search_restaurants"
                        ]
                        if len(new_active) != len(active_tools) and not search_cap_recorded:
                            search_cap_recorded = True
                            tracer.record(
                                "search_cap_reached",
                                status="ok",
                                metadata={"search_calls_this_turn": search_calls_this_turn, "iteration": iteration},
                            )
                        active_tools = new_active
                    tracer.record("model_request_initiated", metadata={"iteration": iteration, "model": settings.groq_model})
                    m_t0 = time.perf_counter()
                    call_kwargs: dict[str, Any] = {
                        "model": settings.groq_model,
                        "messages": messages,
                        "max_tokens": settings.groq_max_completion_tokens,
                        "temperature": 0.0,
                    }
                    if active_tools:
                        call_kwargs["tools"] = active_tools
                        call_kwargs["tool_choice"] = "auto"
                    used_key_slot: int | None = None
                    failover_count = 0
                    if groq_pool is not None:
                        response, used_key_slot, failover_count = await groq_pool.create_chat_completion(
                            max_retries=settings.groq_max_retries,
                            on_failover=lambda meta: tracer.record(
                                "groq_key_failover",
                                status="ok",
                                metadata=meta,
                            ),
                            **call_kwargs,
                        )
                    else:
                        assert groq is not None
                        response = await _call_groq_with_retry(groq, **call_kwargs)
                    m_dur = int((time.perf_counter() - m_t0) * 1000)
                    model_latency_ms += m_dur

                    p_tok = 0
                    c_tok = 0
                    if getattr(response, "usage", None):
                        p_tok = getattr(response.usage, "prompt_tokens", 0) or 0
                        c_tok = getattr(response.usage, "completion_tokens", 0) or 0
                        prompt_tokens += p_tok
                        completion_tokens += c_tok

                    choice = response.choices[0].message
                    tool_calls = getattr(choice, "tool_calls", None) or []
                    resp_meta: dict[str, Any] = {
                        "iteration": iteration,
                        "prompt_tokens": p_tok,
                        "completion_tokens": c_tok,
                        "tool_calls": [tc.function.name for tc in tool_calls],
                    }
                    if used_key_slot is not None:
                        resp_meta["groq_key_slot"] = used_key_slot
                        resp_meta["groq_failover_count"] = failover_count
                    tracer.record(
                        "model_response_received",
                        duration_ms=m_dur,
                        metadata=resp_meta,
                    )

                    if not tool_calls:
                        final_text = choice.content or "I'm sorry, I couldn't complete that request."
                        reply_parts.append(final_text)
                        if ttft_ms is None:
                            ttft_ms = int((time.perf_counter() - start_time) * 1000)
                        yield ("text_delta", {"delta": final_text})
                        break

                    messages.append(
                        {
                            "role": "assistant",
                            "content": choice.content or "",
                            "tool_calls": [
                                {
                                    "id": tc.id,
                                    "type": "function",
                                    "function": {
                                        "name": tc.function.name,
                                        "arguments": tc.function.arguments,
                                    },
                                }
                                for tc in tool_calls
                            ],
                        }
                    )

                    for idx, tc in enumerate(tool_calls):
                        fn_name = tc.function.name
                        summary = TOOL_ACTION_LABELS.get(fn_name, f"Calling {fn_name}...")
                        tool_call_count += 1
                        yield ("tool_call_start", {"tool": fn_name, "summary": summary})
                        req_ev_id = tracer.record(
                            "tool_call_requested",
                            tool_name=fn_name,
                            metadata={"raw_args_len": len(tc.function.arguments or "")},
                        )

                        try:
                            fn_args = json.loads(tc.function.arguments or "{}")
                            if not isinstance(fn_args, dict):
                                raise ValueError("Tool arguments must be a JSON object.")
                        except Exception as exc:
                            tool_failure_count += 1
                            result = {"error": f"Malformed tool arguments: {exc}"}
                            tracer.record(
                                "tool_execution_failed",
                                tool_name=fn_name,
                                status="error",
                                parent_event_id=req_ev_id,
                                metadata={"reason": str(exc)},
                            )
                            traces.append(
                                ToolTraceItem(
                                    tool=fn_name,
                                    status="Error",
                                    summary=summary,
                                    arguments={},
                                    result=result,
                                )
                            )
                            yield (
                                "tool_call_result",
                                {"tool": fn_name, "status": "Error", "result": result},
                            )
                            messages.append(
                                {
                                    "role": "tool",
                                    "tool_call_id": tc.id,
                                    "content": json.dumps(result),
                                }
                            )
                            continue

                        start_ev_id = tracer.record(
                            "tool_execution_started",
                            tool_name=fn_name,
                            parent_event_id=req_ev_id,
                            metadata={"arguments": fn_args},
                        )
                        t_t0 = time.perf_counter()

                        if fn_name == "place_order":
                            allowed, server_hv_flag, block_err = _check_place_order_authorization(
                                user_message,
                                session.pending_total_paise,
                                session.pending_confirmation_id,
                            )
                            tracer.record(
                                "guardrail_evaluated",
                                tool_name=fn_name,
                                parent_event_id=start_ev_id,
                                metadata={"check": "place_order_consent", "allowed": allowed},
                            )
                            if not allowed:
                                guardrail_block_count += 1
                                result = {"error": block_err}
                                tracer.record(
                                    "guardrail_blocked",
                                    tool_name=fn_name,
                                    status="blocked",
                                    parent_event_id=start_ev_id,
                                    metadata={
                                        "category": _classify_guardrail_category(block_err or ""),
                                        "reason": block_err,
                                    },
                                )
                            else:
                                fn_args["confirm_high_value"] = server_hv_flag
                                result = await executor.call_tool(
                                    fn_name, fn_args, req_id=100 + iteration * 10 + idx
                                )
                        elif fn_name == "add_to_cart" and target_qty is not None:
                            dish_id_arg = str(fn_args.get("dish_id", ""))
                            existing = next((ci for ci in cart_items_snapshot if ci.get("dish_id") == dish_id_arg), None)
                            current_qty = int(existing["quantity"]) if existing else 0
                            delta = target_qty - current_qty
                            if delta == 0:
                                result = latest_cart or {"items": cart_items_snapshot, "note": f"Quantity is already {target_qty}."}
                            elif delta > 0:
                                fn_args["quantity"] = delta
                                result = await executor.call_tool(
                                    fn_name, fn_args, req_id=100 + iteration * 10 + idx
                                )
                                if "error" not in result and "items" in result:
                                    cart_items_snapshot = result["items"]
                            else:
                                # Decrement requires existing authenticated cart item endpoint
                                result = {"error": f"Cart currently has {current_qty} of {dish_id_arg}; cannot reduce via add_to_cart. Use cart controls to reduce to {target_qty}."}
                        else:
                            call_key = f"{fn_name}:{json.dumps(fn_args, sort_keys=True)}"
                            if fn_name in {"search_restaurants", "get_menu", "view_cart"} and call_key in seen_tool_calls:
                                result = seen_tool_calls[call_key]
                                tracer.record(
                                    "tool_call_deduplicated",
                                    tool_name=fn_name,
                                    parent_event_id=start_ev_id,
                                    metadata={"reused_cached_result": True},
                                )
                            elif fn_name == "search_restaurants" and search_calls_this_turn >= 2:
                                if not search_cap_recorded:
                                    search_cap_recorded = True
                                    tracer.record(
                                        "search_cap_reached",
                                        status="ok",
                                        tool_name=fn_name,
                                        parent_event_id=start_ev_id,
                                        metadata={"search_calls_this_turn": search_calls_this_turn},
                                    )
                                result = (
                                    {
                                        **last_open_search_result,
                                        "note": "Search limit (2) reached for this turn; use get_menu or recommend directly from these candidates.",
                                    }
                                    if last_open_search_result is not None
                                    else {
                                        "error": "Search limit (2) reached for this turn; please clarify or refine your request."
                                    }
                                )
                                tracer.record(
                                    "tool_call_deduplicated",
                                    tool_name=fn_name,
                                    parent_event_id=start_ev_id,
                                    metadata={"reused_turn_candidates": last_open_search_result is not None},
                                )
                            else:
                                result = await executor.call_tool(
                                    fn_name, fn_args, req_id=100 + iteration * 10 + idx
                                )
                                if "error" not in result and not result.get("mcp_is_error") and fn_name in {"search_restaurants", "get_menu", "view_cart"}:
                                    seen_tool_calls[call_key] = result
                                if fn_name == "search_restaurants" and "error" not in result and not result.get("mcp_is_error"):
                                    search_calls_this_turn += 1
                                    open_hits = [r for r in (result.get("restaurants") or []) if r.get("is_open", True)]
                                    if open_hits:
                                        last_open_search_result = result
                                if fn_name == "add_to_cart" and "error" not in result and not result.get("mcp_is_error") and "items" in result:
                                    cart_items_snapshot = result["items"]

                        t_dur = int((time.perf_counter() - t_t0) * 1000)
                        mcp_latency_ms += t_dur
                        status_label = "Error" if ("error" in result or result.get("mcp_is_error")) else "Success"

                        if status_label == "Error":
                            tool_failure_count += 1
                            err_text = str(result.get("error", ""))
                            tracer.record(
                                "tool_execution_failed",
                                tool_name=fn_name,
                                status="error",
                                duration_ms=t_dur,
                                parent_event_id=start_ev_id,
                                metadata={"reason": err_text},
                            )
                            cat = _classify_guardrail_category(err_text)
                            if cat in {"allergen", "diet", "budget", "high_value", "confirmation"}:
                                guardrail_block_count += 1
                                tracer.record(
                                    "guardrail_blocked",
                                    tool_name=fn_name,
                                    status="blocked",
                                    parent_event_id=start_ev_id,
                                    metadata={"category": cat, "reason": err_text},
                                )
                        else:
                            tracer.record(
                                "tool_execution_completed",
                                tool_name=fn_name,
                                status="ok",
                                duration_ms=t_dur,
                                parent_event_id=start_ev_id,
                                metadata={"arguments": fn_args, "result_keys": list(result.keys())},
                            )

                        traces.append(
                            ToolTraceItem(
                                tool=fn_name,
                                status=status_label,
                                summary=summary,
                                arguments=fn_args,
                                result=result,
                            )
                        )
                        yield (
                            "tool_call_result",
                            {"tool": fn_name, "status": status_label, "result": result},
                        )

                        if fn_name == "add_to_cart" and status_label == "Success":
                            latest_cart = result
                            session.pending_confirmation_id = None
                            session.pending_total_paise = None
                            yield ("cart_updated", {"cart": result})
                        elif fn_name == "view_cart" and status_label == "Success":
                            latest_cart = result
                        elif fn_name == "preview_order" and status_label == "Success":
                            session.pending_confirmation_id = result.get("confirmation_id")
                            session.pending_total_paise = result.get("total_paise")
                            confirmation_required = True
                            is_hv = (session.pending_total_paise or 0) > settings.high_value_order_threshold_paise
                            tracer.record(
                                "order_preview_generated",
                                tool_name=fn_name,
                                parent_event_id=start_ev_id,
                                metadata={"total_paise": session.pending_total_paise},
                            )
                            tracer.record(
                                "confirmation_requested",
                                tool_name=fn_name,
                                parent_event_id=start_ev_id,
                                metadata={"high_value": is_hv, "total_paise": session.pending_total_paise},
                            )
                            yield (
                                "confirmation_required",
                                {
                                    "confirmation_id": session.pending_confirmation_id,
                                    "preview": result,
                                },
                            )
                        elif fn_name == "place_order" and status_label == "Success":
                            session.pending_confirmation_id = None
                            session.pending_total_paise = None
                            confirmation_required = False
                            tracer.record(
                                "order_placed",
                                tool_name=fn_name,
                                parent_event_id=start_ev_id,
                                metadata={"order_id": result.get("order_id"), "total_paise": result.get("total_paise")},
                            )
                            yield ("order_placed", {"order": result})

                        compact_for_llm = _compact_tool_result_for_llm(fn_name, result, profile_context)
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "content": json.dumps(compact_for_llm),
                            }
                        )
            except BadRequestError as exc:
                is_tool_json = "tool_use_failed" in str(exc)
                logger.warning("Groq BadRequestError during turn (tool_use_failed=%s)", is_tool_json)

                # Safe recovery path: never execute a malformed tool call. Instead, reply using
                # already-verified catalog results or a single tool-free completion.
                recovered_text: str | None = None
                if is_tool_json and last_open_search_result is not None:
                    top_rests = [
                        r for r in (last_open_search_result.get("restaurants") or [])
                        if r.get("is_open", True)
                    ][:4]
                    if top_rests:
                        lines = ["Here are the matching open options I found from our catalog:"]
                        for r in top_rests:
                            lines.append(
                                f"- **{r.get('name')}** ({r.get('cuisine')}, "
                                f"~{r.get('estimated_delivery_minutes')} min ETA, rating {r.get('rating')})"
                            )
                        lines.append("\nTell me which restaurant or dish you'd like to explore.")
                        recovered_text = "\n".join(lines)

                if is_tool_json and recovered_text is None:
                    try:
                        safe_msgs = [
                            *messages,
                            {
                                "role": "system",
                                "content": (
                                    "Do NOT call any tools in this reply. Answer the user concisely "
                                    "using only verified facts already in this conversation, or ask "
                                    "one clear clarifying question if needed. Never invent restaurants or prices."
                                ),
                            },
                        ]
                        fallback_kwargs: dict[str, Any] = {
                            "model": settings.groq_model,
                            "messages": safe_msgs,
                            "max_tokens": settings.groq_max_completion_tokens,
                            "temperature": 0.0,
                        }
                        if groq_pool is not None:
                            fb_resp, _, _ = await groq_pool.create_chat_completion(
                                max_retries=1, **fallback_kwargs
                            )
                        else:
                            assert groq is not None
                            fb_resp = await _call_groq_with_retry(groq, max_retries=1, **fallback_kwargs)
                        fb_content = (fb_resp.choices[0].message.content or "").strip()
                        if fb_content:
                            recovered_text = fb_content
                    except Exception:
                        recovered_text = None

                if recovered_text:
                    tracer.record(
                        "tool_use_failed_recovered",
                        status="ok",
                        metadata={"used_cached_search": last_open_search_result is not None},
                    )
                    reply_parts.append(recovered_text)
                    if ttft_ms is None:
                        ttft_ms = int((time.perf_counter() - start_time) * 1000)
                    yield ("text_delta", {"delta": recovered_text})
                else:
                    turn_status = "error"
                    err_msg = (
                        "The AI model returned a malformed tool call that could not be safely executed. "
                        "Your cart and order history were not modified. Please rephrase or try again."
                        if is_tool_json
                        else "I encountered a request formatting error with the AI service. Your cart was not modified. Please try again."
                    )
                    tracer.record(
                        "final_response_completed",
                        status="error",
                        metadata={"reason": "tool_use_failed" if is_tool_json else "bad_request"},
                    )
                    reply_parts.append(err_msg)
                    if ttft_ms is None:
                        ttft_ms = int((time.perf_counter() - start_time) * 1000)
                    yield ("error", {"detail": err_msg})
                    yield ("text_delta", {"delta": err_msg})
            except RateLimitError:
                turn_status = "error"
                logger.warning("Groq 429 rate limit exhausted during turn")
                err_msg = (
                    "The AI service is temporarily rate-limited. "
                    "Your cart and conversation are preserved — please wait a few seconds and retry."
                )
                tracer.record("final_response_completed", status="error", metadata={"reason": "rate_limit_429"})
                reply_parts.append(err_msg)
                if ttft_ms is None:
                    ttft_ms = int((time.perf_counter() - start_time) * 1000)
                yield ("error", {"detail": err_msg})
                yield ("text_delta", {"delta": err_msg})
            except Exception as exc:
                turn_status = "error"
                logger.exception("Error during Genie orchestration turn")
                err_msg = "I encountered a temporary issue with the AI service. Please try again."
                tracer.record("final_response_completed", status="error", metadata={"reason": type(exc).__name__})
                reply_parts.append(err_msg)
                if ttft_ms is None:
                    ttft_ms = int((time.perf_counter() - start_time) * 1000)
                yield ("error", {"detail": err_msg})
                yield ("text_delta", {"delta": err_msg})

            if not reply_parts and last_open_search_result is not None:
                top_rests = [r for r in (last_open_search_result.get("restaurants") or []) if r.get("is_open", True)][:3]
                if top_rests:
                    lines = ["Here are the matching open options I found from our catalog (simulated ETAs):"]
                    for r in top_rests:
                        lines.append(
                            f"- **{r.get('name')}** ({r.get('id')}, {r.get('cuisine')}, "
                            f"~{r.get('estimated_delivery_minutes')} min ETA, rating {r.get('rating')})"
                        )
                    lines.append("Tell me which restaurant's menu you'd like me to check.")
                    fallback = "\n".join(lines)
                    reply_parts.append(fallback)
                    if ttft_ms is None:
                        ttft_ms = int((time.perf_counter() - start_time) * 1000)
                    yield ("text_delta", {"delta": fallback})
            reply = "".join(reply_parts) or "I'm sorry, I couldn't complete that request."
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            db.add(
                ChatMessage(
                    session_id=session.id,
                    role="assistant",
                    content=reply,
                    tool_traces=[t.model_dump() for t in traces],
                )
            )
            db.commit()

            tracer.record(
                "final_response_completed",
                status="ok" if turn_status == "success" else "error",
                duration_ms=latency_ms,
                metadata={"reply_length": len(reply)},
            )
            usage = UsageMetrics(
                model=settings.groq_model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                latency_ms=latency_ms,
                estimated_cost_usd=_estimate_cost_usd(prompt_tokens, completion_tokens),
            )
            final_response = ChatResponse(
                session_id=session.id,
                reply=reply,
                constraints=constraints,
                tool_traces=traces,
                cart=latest_cart,
                confirmation_required=confirmation_required,
                confirmation_id=session.pending_confirmation_id,
                usage=usage,
            )
            yield ("message_complete", final_response.model_dump())
        finally:
            total_ms = int((time.perf_counter() - start_time) * 1000)
            tracer.finish(
                status=turn_status,
                total_duration_ms=total_ms,
                ttfe_ms=ttfe_ms,
                ttft_ms=ttft_ms,
                model_latency_ms=model_latency_ms,
                mcp_latency_ms=mcp_latency_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                estimated_cost_usd=_estimate_cost_usd(prompt_tokens, completion_tokens),
                tool_call_count=tool_call_count,
                tool_failure_count=tool_failure_count,
                guardrail_block_count=guardrail_block_count,
            )
            await executor.close()

    async def run_turn(
        self,
        db: Session,
        session: ChatSession,
        user_message: str,
        executor: MCPToolExecutor,
    ) -> ChatResponse:
        final_payload: dict[str, Any] | None = None
        async for event, data in self.run_turn_events(db, session, user_message, executor):
            if event == "message_complete":
                final_payload = data
        assert final_payload is not None
        return ChatResponse.model_validate(final_payload)


async def stream_turn_sse(
    orchestrator: GenieOrchestrator,
    db: Session,
    session: ChatSession,
    user_message: str,
    executor: MCPToolExecutor,
) -> AsyncGenerator[str, None]:
    async for event, data in orchestrator.run_turn_events(db, session, user_message, executor):
        yield _sse(event, data)
