import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.observability.models import AITrace, AITraceEvent
from app.observability.sanitizer import pseudonymize_user_id, sanitize_metadata

logger = logging.getLogger(__name__)


class LiveEventBroadcaster:
    """In-process fan-out queue for admin-only live observability SSE streams."""

    def __init__(self, max_queue_size: int = 200) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._max_queue_size = max_queue_size

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    def publish(self, event: dict[str, Any]) -> None:
        dead: list[asyncio.Queue[dict[str, Any]]] = []
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                dead.append(q)
            except Exception:
                dead.append(q)
        for q in dead:
            self._subscribers.discard(q)


live_broadcaster = LiveEventBroadcaster()


class TraceCollector:
    """Isolated, fail-safe execution tracer. Errors here must never break food ordering."""

    def __init__(
        self,
        db: Session,
        session_id: str | None,
        user_id: int,
        model: str,
        trace_id: str | None = None,
    ) -> None:
        self.db = db
        self.trace_id = trace_id or uuid.uuid4().hex
        self.session_id = session_id
        self.user_ref = pseudonymize_user_id(user_id)
        self.model = model
        self._created = False
        self._root_event_id: int | None = None

    def start(self) -> None:
        try:
            trace = AITrace(
                id=self.trace_id,
                session_id=self.session_id,
                user_ref=self.user_ref,
                model=self.model,
                status="running",
            )
            self.db.add(trace)
            self.db.commit()
            self._created = True
        except Exception:
            logger.exception("Observability trace start failed (non-fatal)")
            self.db.rollback()

    def record(
        self,
        event_type: str,
        status: str = "ok",
        tool_name: str | None = None,
        duration_ms: int | None = None,
        parent_event_id: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> int | None:
        if not self._created:
            return None
        safe_meta = sanitize_metadata(metadata)
        try:
            ev = AITraceEvent(
                trace_id=self.trace_id,
                parent_event_id=parent_event_id if parent_event_id is not None else self._root_event_id,
                event_type=event_type,
                tool_name=tool_name,
                status=status,
                duration_ms=duration_ms,
                metadata_json=safe_meta,
            )
            self.db.add(ev)
            self.db.commit()
            self.db.refresh(ev)
            if self._root_event_id is None and event_type == "request_received":
                self._root_event_id = ev.id
            live_broadcaster.publish(
                {
                    "id": ev.id,
                    "trace_id": self.trace_id,
                    "parent_event_id": ev.parent_event_id,
                    "session_id": self.session_id,
                    "event_type": ev.event_type,
                    "tool_name": ev.tool_name,
                    "status": ev.status,
                    "duration_ms": ev.duration_ms,
                    "metadata": safe_meta,
                    "created_at": ev.created_at.isoformat(),
                }
            )
            return ev.id
        except Exception:
            logger.exception("Observability event record failed (non-fatal)")
            self.db.rollback()
            return None

    def finish(
        self,
        status: str,
        total_duration_ms: int,
        ttfe_ms: int | None = None,
        ttft_ms: int | None = None,
        model_latency_ms: int = 0,
        mcp_latency_ms: int = 0,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        estimated_cost_usd: float | None = None,
        tool_call_count: int = 0,
        tool_failure_count: int = 0,
        guardrail_block_count: int = 0,
    ) -> None:
        if not self._created:
            return
        try:
            trace = self.db.get(AITrace, self.trace_id)
            if trace is None:
                return
            trace.status = status
            trace.total_duration_ms = total_duration_ms
            trace.ttfe_ms = ttfe_ms
            trace.ttft_ms = ttft_ms
            trace.model_latency_ms = model_latency_ms
            trace.mcp_latency_ms = mcp_latency_ms
            trace.prompt_tokens = prompt_tokens
            trace.completion_tokens = completion_tokens
            trace.estimated_cost_usd = estimated_cost_usd
            trace.tool_call_count = tool_call_count
            trace.tool_failure_count = tool_failure_count
            trace.guardrail_block_count = guardrail_block_count
            trace.completed_at = datetime.now(timezone.utc)
            self.db.commit()
        except Exception:
            logger.exception("Observability trace finish failed (non-fatal)")
            self.db.rollback()
