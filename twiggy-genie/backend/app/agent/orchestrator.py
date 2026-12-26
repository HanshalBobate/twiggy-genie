import json
import logging
import time
from collections.abc import AsyncGenerator
from typing import Any

from groq import AsyncGroq
from sqlalchemy.orm import Session

from app.agent.prompts import build_system_prompt
from app.agent.safety import (
    extract_constraints,
    is_explicit_confirmation,
    is_high_value_confirmation,
)
from app.agent.schemas import ChatResponse, ToolTraceItem, UsageMetrics
from app.agent.tool_executor import MCPClientError, MCPToolExecutor
from app.config import settings
from app.intelligence.understanding import understand_message
from app.models.chat import ChatMessage, ChatSession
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
    # openai/gpt-oss-120b pricing is configurable; return None instead of fabricating rates
    return None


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
) -> tuple[bool, bool, str | None]:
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


class GenieOrchestrator:
    def __init__(self, groq_client: AsyncGroq | None = None) -> None:
        self.groq_client = groq_client

    def _get_groq(self) -> AsyncGroq:
        if self.groq_client is not None:
            return self.groq_client
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        return AsyncGroq(
            api_key=settings.groq_api_key,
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

            history_msgs = [
                {"role": m.role, "content": m.content}
                for m in session.messages[-12:]
            ]
            tracer.record(
                "context_loaded",
                metadata={"history_count": len(history_msgs), "constraints": constraints},
            )
            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": build_system_prompt(constraints, session.pending_confirmation_id),
                },
                *history_msgs,
            ]

            try:
                groq = self._get_groq()
                for iteration in range(settings.agent_max_iterations):
                    tracer.record("model_request_initiated", metadata={"iteration": iteration, "model": settings.groq_model})
                    m_t0 = time.perf_counter()
                    response = await groq.chat.completions.create(
                        model=settings.groq_model,
                        messages=messages,
                        tools=tools,
                        tool_choice="auto",
                    )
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
                    tracer.record(
                        "model_response_received",
                        duration_ms=m_dur,
                        metadata={
                            "iteration": iteration,
                            "prompt_tokens": p_tok,
                            "completion_tokens": c_tok,
                            "tool_calls": [tc.function.name for tc in tool_calls],
                        },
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
                                user_message, session.pending_total_paise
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
                            else:
                                result = await executor.call_tool(
                                    fn_name, fn_args, req_id=100 + iteration * 10 + idx
                                )
                                if "error" not in result and fn_name in {"search_restaurants", "get_menu", "view_cart"}:
                                    seen_tool_calls[call_key] = result

                        t_dur = int((time.perf_counter() - t_t0) * 1000)
                        mcp_latency_ms += t_dur
                        status_label = "Error" if "error" in result else "Success"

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

                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "content": json.dumps(result),
                            }
                        )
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
