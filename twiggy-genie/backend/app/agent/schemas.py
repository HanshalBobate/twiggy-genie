from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str | None = None
    stream: bool = False


class ToolTraceItem(BaseModel):
    tool: str
    status: str
    summary: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None


class UsageMetrics(BaseModel):
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0
    estimated_cost_usd: float | None = None
    is_cost_estimate: bool = True


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    constraints: dict[str, Any] = Field(default_factory=dict)
    tool_traces: list[ToolTraceItem] = Field(default_factory=list)
    cart: dict[str, Any] | None = None
    confirmation_required: bool = False
    confirmation_id: str | None = None
    usage: UsageMetrics | None = None


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    tool_traces: list[dict[str, Any]] | None = None
    created_at: datetime


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str | None
    constraints: dict[str, Any]
    pending_confirmation_id: str | None
    pending_total_paise: int | None
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageOut] = Field(default_factory=list)
