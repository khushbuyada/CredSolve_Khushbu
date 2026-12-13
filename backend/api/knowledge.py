"""Knowledge Base and Continuous Learning (human feedback & AI correction) routes."""

from __future__ import annotations

import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import (
    AuditLog,
    Case,
    ClassificationEvent,
    FeedbackRecord,
    KnowledgeEntry,
    User,
)
from backend.rbac import get_current_user, require_permission
from backend.schemas import FeedbackRequest, KnowledgeCreateRequest

router = APIRouter(prefix="/api", tags=["knowledge"])


@router.get("/knowledge")
def list_knowledge(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "knowledge:read")
    entries = db.query(KnowledgeEntry).order_by(KnowledgeEntry.created_at.desc()).all()
    feedbacks = db.query(FeedbackRecord).order_by(FeedbackRecord.created_at.desc()).all()
    return {
        "entries": [
            {
                "id": e.id,
                "kind": e.kind,
                "title": e.title,
                "summary": e.summary,
                "content": e.content,
                "tags": json.loads(e.tags_json or "[]"),
                "source_case_id": e.source_case_id,
                "is_active": e.is_active,
                "conflict_note": e.conflict_note,
                "created_at": e.created_at,
            }
            for e in entries
        ],
        "feedback": [
            {
                "id": f.id,
                "case_id": f.case_id,
                "submitted_by": f.submitted_by,
                "feedback_type": f.feedback_type,
                "expected_value": f.expected_value,
                "actual_value": f.actual_value,
                "notes": f.notes,
                "created_at": f.created_at,
            }
            for f in feedbacks
        ],
    }


@router.post("/knowledge")
def create_knowledge(
    payload: KnowledgeCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "knowledge:write")
    entry = KnowledgeEntry(
        id=f"KB-{uuid.uuid4().hex[:8].upper()}",
        kind=payload.kind,
        title=payload.title,
        summary=payload.summary,
        content=payload.content,
        tags_json=json.dumps(payload.tags),
        is_active=True,
    )
    db.add(entry)
    db.commit()
    return {"id": entry.id, "title": entry.title}


@router.post("/feedback")
def submit_feedback(
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "feedback:submit")
    case = db.query(Case).filter(Case.id == payload.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    fb = FeedbackRecord(
        id=f"FB-{uuid.uuid4().hex[:6].upper()}",
        case_id=payload.case_id,
        submitted_by=current_user.name,
        feedback_type=payload.feedback_type,
        expected_value=payload.expected_value,
        actual_value=payload.actual_value,
        notes=payload.notes,
        applied_to_kb=True,
    )
    db.add(fb)

    if payload.feedback_type == "classification_override":
        prev = case.classification
        case.classification = payload.expected_value
        case.classification_reason = f"Human override by {current_user.name}: {payload.notes}"
        db.add(
            ClassificationEvent(
                case_id=case.id,
                previous_classification=prev,
                new_classification=payload.expected_value,
                confidence=1.0,
                reason=f"Human feedback override: {payload.notes}",
                evidence_json=json.dumps(["human_feedback"]),
                triggered_by=current_user.name,
            )
        )

    db.add(
        KnowledgeEntry(
            id=f"KB-{uuid.uuid4().hex[:8].upper()}",
            kind="feedback_correction",
            title=f"Correction ({payload.feedback_type}) on {case.title[:60]}",
            summary=f"Expected '{payload.expected_value}' instead of '{payload.actual_value}'",
            content=f"Case {case.id}: {payload.notes}",
            tags_json=json.dumps(["feedback", payload.feedback_type]),
            source_case_id=case.id,
        )
    )
    db.add(
        AuditLog(
            case_id=case.id,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="feedback_submitted",
            input_summary=f"type={payload.feedback_type} expected={payload.expected_value}",
            output_summary=f"kb_updated=true",
            status="success",
        )
    )
    db.commit()
    return {"feedback_id": fb.id, "applied_to_kb": True}
