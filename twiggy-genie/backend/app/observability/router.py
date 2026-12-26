import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.observability.collector import live_broadcaster
from app.observability.metrics import (
    compute_overview,
    compute_safety_metrics,
    compute_tool_metrics,
)
from app.observability.models import AITrace, AITraceEvent
from app.observability.schemas import (
    ObservabilityOverviewOut,
    PaginatedTracesOut,
    SafetyMetricsOut,
    ToolMetricOut,
    TraceDetailOut,
    TraceEventOut,
    TraceSummaryOut,
)

router = APIRouter(prefix="/api/admin/observability", tags=["admin-observability"])


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )
    return current_user


@router.get("/overview", response_model=ObservabilityOverviewOut)
def get_overview(
    hours: int | None = Query(default=None, ge=1, le=720),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ObservabilityOverviewOut:
    return compute_overview(db, hours=hours)


@router.get("/traces", response_model=PaginatedTracesOut)
def list_traces(
    q: str | None = Query(default=None, max_length=128),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(running|success|error)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedTracesOut:
    stmt = select(AITrace)
    count_stmt = select(func.count()).select_from(AITrace)

    if status_filter:
        stmt = stmt.where(AITrace.status == status_filter)
        count_stmt = count_stmt.where(AITrace.status == status_filter)
    if q:
        pattern = f"%{q}%"
        cond = AITrace.id.ilike(pattern) | AITrace.session_id.ilike(pattern) | AITrace.model.ilike(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.scalar(count_stmt) or 0
    rows = list(
        db.scalars(stmt.order_by(AITrace.created_at.desc()).offset(offset).limit(limit)).all()
    )
    return PaginatedTracesOut(
        total=total,
        limit=limit,
        offset=offset,
        items=[TraceSummaryOut.model_validate(r) for r in rows],
    )


@router.get("/traces/{trace_id}", response_model=TraceDetailOut)
def get_trace_detail(
    trace_id: str,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TraceDetailOut:
    trace = db.get(AITrace, trace_id)
    if trace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trace not found.",
        )
    events = list(
        db.scalars(
            select(AITraceEvent)
            .where(AITraceEvent.trace_id == trace_id)
            .order_by(AITraceEvent.id.asc())
        ).all()
    )
    return TraceDetailOut(
        trace=TraceSummaryOut.model_validate(trace),
        events=[TraceEventOut.model_validate(e) for e in events],
    )


@router.get("/tools", response_model=list[ToolMetricOut])
def get_tool_metrics(
    hours: int | None = Query(default=None, ge=1, le=720),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[ToolMetricOut]:
    return compute_tool_metrics(db, hours=hours)


@router.get("/safety", response_model=SafetyMetricsOut)
def get_safety_metrics(
    hours: int | None = Query(default=None, ge=1, le=720),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SafetyMetricsOut:
    return compute_safety_metrics(db, hours=hours)


@router.get("/live")
async def stream_live_events(
    request: Request,
    _admin: User = Depends(require_admin),
) -> StreamingResponse:
    async def _gen():
        q = live_broadcaster.subscribe()
        try:
            yield "event: connected\ndata: {\"status\":\"ok\"}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"event: trace_event\ndata: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            live_broadcaster.unsubscribe(q)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
