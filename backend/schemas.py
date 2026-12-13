"""Pydantic schemas for API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: str
    team: str

    class Config:
        from_attributes = True


class CaseCreateRequest(BaseModel):
    title: str | None = None
    description: str = Field(..., min_length=3)
    priority: str = "P2"


class CaseMessageRequest(BaseModel):
    content: str = Field(..., min_length=1)
    as_stakeholder: bool = False
    stakeholder_name: str | None = None
    stakeholder_role: str | None = None


class ConflictResolutionRequest(BaseModel):
    chosen_position: str = Field(..., description="'A', 'B', or 'custom'")
    resolution_notes: str = Field(..., min_length=3)


class PRReviewRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve_and_merge|reject)$")
    comment: str = ""


class TicketUpdateRequest(BaseModel):
    status: str
    blocker: str | None = None


class ValidationRequest(BaseModel):
    resolved_satisfactorily: bool
    notes: str = ""


class FeedbackRequest(BaseModel):
    case_id: str
    feedback_type: str = Field(..., pattern="^(classification_override|fix_rejected|prd_correction|positive)$")
    expected_value: str
    actual_value: str
    notes: str = ""


class KnowledgeCreateRequest(BaseModel):
    kind: str = "business_rule"
    title: str
    summary: str
    content: str
    tags: list[str] = []


class FollowUpRespondRequest(BaseModel):
    response_text: str


class CaseSummaryOut(BaseModel):
    id: str
    title: str
    description: str
    requester_id: str
    status: str
    classification: str
    classification_confidence: float
    classification_reason: str
    priority: str
    assigned_role: str
    blocker_reason: str | None
    reopen_count: int
    total_tokens: int
    total_cost_usd: float
    total_latency_ms: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CaseDetailOut(BaseModel):
    case: CaseSummaryOut
    belief_state: dict[str, Any]
    pending_questions: list[str]
    asked_questions: list[str]
    messages: list[dict[str, Any]]
    classification_events: list[dict[str, Any]]
    prds: list[dict[str, Any]]
    conflicts: list[dict[str, Any]]
    tickets: list[dict[str, Any]]
    pull_requests: list[dict[str, Any]]
    follow_ups: list[dict[str, Any]]
    audit_logs: list[dict[str, Any]]
