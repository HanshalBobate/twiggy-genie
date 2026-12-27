"""Lightweight aggregate-only stats endpoint for the /admin demo dashboard.

Returns ONLY non-PII aggregate counts (no user emails, names, addresses, prompts,
or secret values).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.commerce import Order
from app.observability.models import AITrace, AITraceEvent

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/demo")
def get_demo_stats(db: Session = Depends(get_db)) -> dict:
    # Order aggregates (no user PII)
    total_orders = db.scalar(select(func.count()).select_from(Order)) or 0
    revenue_paise = db.scalar(select(func.coalesce(func.sum(Order.total_paise), 0))) or 0
    status_rows = db.execute(
        select(Order.status, func.count()).group_by(Order.status)
    ).all()
    orders_by_status = {str(status): int(count) for status, count in status_rows}

    # AI trace aggregates
    total_turns = db.scalar(select(func.count()).select_from(AITrace)) or 0
    error_turns = (
        db.scalar(select(func.count()).select_from(AITrace).where(AITrace.status == "error"))
        or 0
    )
    prompt_tokens = (
        db.scalar(select(func.coalesce(func.sum(AITrace.prompt_tokens), 0))) or 0
    )
    completion_tokens = (
        db.scalar(select(func.coalesce(func.sum(AITrace.completion_tokens), 0))) or 0
    )
    guardrail_blocks = (
        db.scalar(select(func.coalesce(func.sum(AITrace.guardrail_block_count), 0))) or 0
    )

    # Event-level counters
    event_rows = db.execute(
        select(AITraceEvent.event_type, func.count()).group_by(AITraceEvent.event_type)
    ).all()
    event_counts = {str(et): int(cnt) for et, cnt in event_rows}

    groq_api_calls = event_counts.get("model_request_initiated", 0)
    fast_path_hits = event_counts.get("fast_path_handled", 0)
    groq_failovers = event_counts.get("groq_key_failover", 0)
    tool_use_recovered = event_counts.get("tool_use_failed_recovered", 0)
    search_caps = event_counts.get("search_cap_reached", 0)

    # Each deterministic Fast-Path + Local RAG hit typically replaces ~2 LLM calls
    # (1 tool-selection call + 1 response-synthesis call).
    estimated_calls_saved = fast_path_hits * 2
    baseline_calls = groq_api_calls + estimated_calls_saved
    savings_pct = (
        round((estimated_calls_saved / baseline_calls) * 100, 1)
        if baseline_calls > 0
        else 0.0
    )

    # Recent anonymized turns
    recent_rows = list(
        db.scalars(select(AITrace).order_by(AITrace.created_at.desc()).limit(12)).all()
    )
    recent_ids = [r.id for r in recent_rows]
    fast_path_trace_ids: set[str] = set()
    if recent_ids:
        fp_rows = db.scalars(
            select(AITraceEvent.trace_id).where(
                AITraceEvent.trace_id.in_(recent_ids),
                AITraceEvent.event_type == "fast_path_handled",
            )
        ).all()
        fast_path_trace_ids = set(fp_rows)

    recent_traces = [
        {
            "id_short": r.id[:8],
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "status": r.status,
            "route": "fast_path" if r.id in fast_path_trace_ids else "groq_llm",
            "tool_calls": r.tool_call_count,
            "total_tokens": (r.prompt_tokens or 0) + (r.completion_tokens or 0),
            "latency_ms": r.total_duration_ms or 0,
            "guardrail_blocks": r.guardrail_block_count or 0,
        }
        for r in recent_rows
    ]

    return {
        "orders": {
            "total": int(total_orders),
            "total_revenue_paise": int(revenue_paise),
            "by_status": orders_by_status,
        },
        "ai": {
            "total_turns": int(total_turns),
            "error_turns": int(error_turns),
            "groq_api_calls": int(groq_api_calls),
            "fast_path_hits": int(fast_path_hits),
            "estimated_api_calls_saved": int(estimated_calls_saved),
            "baseline_calls_without_fast_path": int(baseline_calls),
            "savings_pct": savings_pct,
            "groq_failovers": int(groq_failovers),
            "tool_use_recovered": int(tool_use_recovered),
            "search_caps_triggered": int(search_caps),
            "guardrail_blocks": int(guardrail_blocks),
            "prompt_tokens": int(prompt_tokens),
            "completion_tokens": int(completion_tokens),
            "total_tokens": int(prompt_tokens + completion_tokens),
        },
        "recent_traces": recent_traces,
    }
