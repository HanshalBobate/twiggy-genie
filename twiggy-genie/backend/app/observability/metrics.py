import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.observability.models import AITrace, AITraceEvent
from app.observability.schemas import (
    ObservabilityOverviewOut,
    SafetyMetricsOut,
    ToolMetricOut,
)

MCP_TOOL_NAMES = [
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
]


def percentile(values: list[int | float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = min(len(s) - 1, max(0, math.ceil(len(s) * pct) - 1))
    return round(float(s[idx]), 2)


def _avg(values: list[int | float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def _cutoff(hours: int | None) -> datetime | None:
    if hours is None or hours <= 0:
        return None
    return datetime.now(timezone.utc) - timedelta(hours=hours)


def compute_overview(db: Session, hours: int | None = None) -> ObservabilityOverviewOut:
    stmt = select(AITrace)
    cutoff = _cutoff(hours)
    if cutoff is not None:
        stmt = stmt.where(AITrace.created_at >= cutoff)
    traces = list(db.scalars(stmt.limit(5000)).all())

    total = len(traces)
    success = sum(1 for t in traces if t.status == "success")
    failed = sum(1 for t in traces if t.status == "error")
    rate = round((success / total) * 100, 2) if total else 0.0

    durations = [t.total_duration_ms for t in traces if t.total_duration_ms > 0]
    model_lats = [t.model_latency_ms for t in traces if t.model_latency_ms > 0]
    mcp_lats = [t.mcp_latency_ms for t in traces if t.mcp_latency_ms > 0]
    ttfes = [t.ttfe_ms for t in traces if t.ttfe_ms is not None]
    ttfts = [t.ttft_ms for t in traces if t.ttft_ms is not None]
    costs = [t.estimated_cost_usd for t in traces if t.estimated_cost_usd is not None]

    prompt_tok = sum(t.prompt_tokens for t in traces)
    comp_tok = sum(t.completion_tokens for t in traces)

    return ObservabilityOverviewOut(
        total_requests=total,
        successful_requests=success,
        failed_requests=failed,
        task_success_rate=rate,
        avg_latency_ms=_avg(durations),
        p50_latency_ms=percentile(durations, 0.50),
        p95_latency_ms=percentile(durations, 0.95),
        p99_latency_ms=percentile(durations, 0.99),
        avg_model_latency_ms=_avg(model_lats),
        avg_mcp_latency_ms=_avg(mcp_lats),
        avg_ttfe_ms=_avg(ttfes),
        avg_ttft_ms=_avg(ttfts),
        total_prompt_tokens=prompt_tok,
        total_completion_tokens=comp_tok,
        total_tokens=prompt_tok + comp_tok,
        estimated_cost_usd=round(sum(costs), 6) if costs else None,
        total_guardrail_blocks=sum(t.guardrail_block_count for t in traces),
        total_tool_calls=sum(t.tool_call_count for t in traces),
        total_tool_failures=sum(t.tool_failure_count for t in traces),
    )


def compute_tool_metrics(db: Session, hours: int | None = None) -> list[ToolMetricOut]:
    stmt = select(AITraceEvent).where(
        AITraceEvent.event_type.in_(["tool_execution_completed", "tool_execution_failed"])
    )
    cutoff = _cutoff(hours)
    if cutoff is not None:
        stmt = stmt.where(AITraceEvent.created_at >= cutoff)
    events = list(db.scalars(stmt.limit(10000)).all())

    buckets: dict[str, list[AITraceEvent]] = {name: [] for name in MCP_TOOL_NAMES}
    for ev in events:
        if ev.tool_name in buckets:
            buckets[ev.tool_name].append(ev)

    out: list[ToolMetricOut] = []
    for tool_name in MCP_TOOL_NAMES:
        evs = buckets[tool_name]
        total = len(evs)
        ok = sum(1 for e in evs if e.event_type == "tool_execution_completed")
        fail = sum(1 for e in evs if e.event_type == "tool_execution_failed")
        lats = [e.duration_ms for e in evs if e.duration_ms is not None]
        out.append(
            ToolMetricOut(
                tool_name=tool_name,
                execution_count=total,
                success_count=ok,
                failure_count=fail,
                success_rate=round((ok / total) * 100, 2) if total else None,
                avg_latency_ms=_avg(lats),
                p95_latency_ms=percentile(lats, 0.95),
            )
        )
    return out


def compute_safety_metrics(db: Session, hours: int | None = None) -> SafetyMetricsOut:
    stmt = select(AITraceEvent).where(
        AITraceEvent.event_type.in_(
            ["guardrail_blocked", "confirmation_requested", "auth_failed"]
        )
    )
    cutoff = _cutoff(hours)
    if cutoff is not None:
        stmt = stmt.where(AITraceEvent.created_at >= cutoff)
    events = list(db.scalars(stmt.limit(10000)).all())

    allergen = dietary = budget = hv = invalid_conf = auth_fail = injection = 0
    for ev in events:
        meta = ev.metadata_json or {}
        reason = str(meta.get("reason", "")).lower()
        category = str(meta.get("category", "")).lower()
        if ev.event_type == "auth_failed":
            auth_fail += 1
        elif ev.event_type == "confirmation_requested":
            if meta.get("high_value"):
                hv += 1
        elif ev.event_type == "guardrail_blocked":
            if category == "allergen" or "allergen" in reason:
                allergen += 1
            elif category == "diet" or "dietary" in reason or "jain" in reason:
                dietary += 1
            elif category == "budget" or "budget" in reason:
                budget += 1
            elif category == "high_value" or "high-value" in reason:
                hv += 1
            elif category == "injection" or "injection" in reason:
                injection += 1
            elif category == "confirmation" or "confirmation" in reason:
                invalid_conf += 1

    total_blocks = sum(1 for e in events if e.event_type == "guardrail_blocked")
    return SafetyMetricsOut(
        allergen_blocks=allergen,
        dietary_blocks=dietary,
        budget_blocks=budget,
        high_value_confirmations=hv,
        invalid_confirmation_attempts=invalid_conf,
        auth_failures=auth_fail,
        prompt_injection_blocks=injection,
        total_guardrail_blocks=total_blocks,
    )
