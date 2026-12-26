from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ObservabilityOverviewOut(BaseModel):
    total_requests: int
    successful_requests: int
    failed_requests: int
    task_success_rate: float
    avg_latency_ms: float | None
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    p99_latency_ms: float | None
    avg_model_latency_ms: float | None
    avg_mcp_latency_ms: float | None
    avg_ttfe_ms: float | None
    avg_ttft_ms: float | None
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float | None
    total_guardrail_blocks: int
    total_tool_calls: int
    total_tool_failures: int


class TraceSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str | None
    user_ref: str
    model: str
    status: str
    total_duration_ms: int
    ttfe_ms: int | None
    ttft_ms: int | None
    model_latency_ms: int
    mcp_latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float | None
    tool_call_count: int
    tool_failure_count: int
    guardrail_block_count: int
    created_at: datetime
    completed_at: datetime | None


class PaginatedTracesOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[TraceSummaryOut]


class TraceEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trace_id: str
    parent_event_id: int | None
    event_type: str
    tool_name: str | None
    status: str
    duration_ms: int | None
    metadata_json: dict[str, Any]
    created_at: datetime


class TraceDetailOut(BaseModel):
    trace: TraceSummaryOut
    events: list[TraceEventOut]


class ToolMetricOut(BaseModel):
    tool_name: str
    execution_count: int
    success_count: int
    failure_count: int
    success_rate: float | None
    avg_latency_ms: float | None
    p95_latency_ms: float | None


class SafetyMetricsOut(BaseModel):
    allergen_blocks: int
    dietary_blocks: int
    budget_blocks: int
    high_value_confirmations: int
    invalid_confirmation_attempts: int
    auth_failures: int
    prompt_injection_blocks: int
    total_guardrail_blocks: int
