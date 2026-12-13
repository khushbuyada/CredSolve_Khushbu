"""Case management, conversation turns, follow-ups, and validation routes."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.agent.lifecycle import trigger_autonomous_followup, validate_case_resolution
from backend.agent.orchestrator import AgentOrchestrator
from backend.db import get_db
from backend.models import (
    AuditLog,
    Case,
    ClassificationEvent,
    ConflictRecord,
    FollowUp,
    Message,
    PRDDocument,
    PRDVersion,
    PullRequest,
    Ticket,
    User,
)
from backend.rbac import get_current_user, require_permission
from backend.schemas import (
    CaseCreateRequest,
    CaseMessageRequest,
    CaseSummaryOut,
    FollowUpRespondRequest,
    ValidationRequest,
)

router = APIRouter(prefix="/api/cases", tags=["cases"])
orchestrator = AgentOrchestrator()


def serialize_case_detail(db: Session, case: Case) -> dict:
    msgs = (
        db.query(Message)
        .filter(Message.case_id == case.id)
        .order_by(Message.id.asc())
        .all()
    )
    cls_events = (
        db.query(ClassificationEvent)
        .filter(ClassificationEvent.case_id == case.id)
        .order_by(ClassificationEvent.id.asc())
        .all()
    )
    prds = db.query(PRDDocument).filter(PRDDocument.case_id == case.id).all()
    prd_out = []
    for p in prds:
        versions = (
            db.query(PRDVersion)
            .filter(PRDVersion.prd_id == p.id)
            .order_by(PRDVersion.version.desc())
            .all()
        )
        prd_out.append(
            {
                "id": p.id,
                "case_id": p.case_id,
                "title": p.title,
                "current_version": p.current_version,
                "status": p.status,
                "approved_by": p.approved_by,
                "approved_at": p.approved_at,
                "versions": [
                    {
                        "version": v.version,
                        "content": json.loads(v.content_json),
                        "change_summary": v.change_summary,
                        "author_type": v.author_type,
                        "created_at": v.created_at,
                    }
                    for v in versions
                ],
            }
        )

    conflicts = db.query(ConflictRecord).filter(ConflictRecord.case_id == case.id).all()
    tickets = db.query(Ticket).filter(Ticket.case_id == case.id).all()
    prs = db.query(PullRequest).filter(PullRequest.case_id == case.id).all()
    followups = db.query(FollowUp).filter(FollowUp.case_id == case.id).all()
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.case_id == case.id)
        .order_by(AuditLog.id.desc())
        .limit(60)
        .all()
    )

    return {
        "case": CaseSummaryOut.model_validate(case).model_dump(),
        "belief_state": json.loads(case.belief_state_json or "{}"),
        "pending_questions": json.loads(case.pending_questions_json or "[]"),
        "asked_questions": json.loads(case.asked_questions_json or "[]"),
        "messages": [
            {
                "id": m.id,
                "sender_type": m.sender_type,
                "sender_id": m.sender_id,
                "sender_name": m.sender_name,
                "sender_role": m.sender_role,
                "content": m.content,
                "metadata": json.loads(m.metadata_json or "{}"),
                "created_at": m.created_at,
            }
            for m in msgs
        ],
        "classification_events": [
            {
                "id": e.id,
                "previous_classification": e.previous_classification,
                "new_classification": e.new_classification,
                "confidence": e.confidence,
                "reason": e.reason,
                "evidence": json.loads(e.evidence_json or "[]"),
                "triggered_by": e.triggered_by,
                "created_at": e.created_at,
            }
            for e in cls_events
        ],
        "prds": prd_out,
        "conflicts": [
            {
                "id": c.id,
                "field_path": c.field_path,
                "stakeholder_a": c.stakeholder_a,
                "position_a": c.position_a,
                "stakeholder_b": c.stakeholder_b,
                "position_b": c.position_b,
                "status": c.status,
                "resolution_notes": c.resolution_notes,
                "resolved_by": c.resolved_by,
                "created_at": c.created_at,
                "resolved_at": c.resolved_at,
            }
            for c in conflicts
        ],
        "tickets": [
            {
                "id": t.id,
                "prd_id": t.prd_id,
                "title": t.title,
                "description": t.description,
                "ticket_type": t.ticket_type,
                "priority": t.priority,
                "status": t.status,
                "assignee_role": t.assignee_role,
                "acceptance_criteria": json.loads(t.acceptance_criteria_json or "[]"),
                "blocker": t.blocker,
                "created_at": t.created_at,
            }
            for t in tickets
        ],
        "pull_requests": [
            {
                "id": p.id,
                "branch_name": p.branch_name,
                "target_file": p.target_file,
                "summary": p.summary,
                "diff_text": p.diff_text,
                "test_command": p.test_command,
                "test_passed": p.test_passed,
                "test_output": p.test_output,
                "status": p.status,
                "reviewed_by": p.reviewed_by,
                "review_comment": p.review_comment,
                "created_at": p.created_at,
            }
            for p in prs
        ],
        "follow_ups": [
            {
                "id": f.id,
                "target_role": f.target_role,
                "target_user": f.target_user,
                "message": f.message,
                "reason": f.reason,
                "status": f.status,
                "response_text": f.response_text,
                "created_at": f.created_at,
            }
            for f in followups
        ],
        "audit_logs": [
            {
                "id": l.id,
                "actor_id": l.actor_id,
                "actor_role": l.actor_role,
                "action": l.action,
                "tool_name": l.tool_name,
                "input_summary": l.input_summary,
                "output_summary": l.output_summary,
                "status": l.status,
                "latency_ms": l.latency_ms,
                "tokens_used": l.tokens_used,
                "cost_usd": l.cost_usd,
                "created_at": l.created_at,
            }
            for l in logs
        ],
    }


@router.get("")
def list_cases(
    status: str | None = Query(default=None),
    classification: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:read")
    q = db.query(Case)
    if status:
        q = q.filter(Case.status == status)
    if classification:
        q = q.filter(Case.classification == classification)
    cases = q.order_by(Case.updated_at.desc()).all()
    return [CaseSummaryOut.model_validate(c).model_dump() for c in cases]


@router.post("")
def create_case(
    payload: CaseCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:create")
    case_id = f"CASE-{uuid.uuid4().hex[:6].upper()}"
    title = (payload.title or payload.description[:72]).strip()

    case = Case(
        id=case_id,
        title=title,
        description=payload.description,
        requester_id=current_user.id,
        priority=payload.priority,
        status="investigating",
    )
    db.add(case)
    db.flush()

    db.add(
        Message(
            case_id=case_id,
            sender_type="user",
            sender_id=current_user.id,
            sender_name=current_user.name,
            sender_role=current_user.role,
            content=payload.description,
        )
    )
    db.commit()

    orchestrator.run_turn(db, case, current_user)
    db.refresh(case)
    return serialize_case_detail(db, case)


@router.get("/{case_id}")
def get_case_detail(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:read")
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return serialize_case_detail(db, case)


@router.post("/{case_id}/messages")
def post_case_message(
    case_id: str,
    payload: CaseMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:reply")
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    sender_type = "stakeholder" if payload.as_stakeholder else "user"
    sender_name = payload.stakeholder_name or current_user.name
    sender_role = payload.stakeholder_role or current_user.role

    db.add(
        Message(
            case_id=case_id,
            sender_type=sender_type,
            sender_id=current_user.id,
            sender_name=sender_name,
            sender_role=sender_role,
            content=payload.content,
        )
    )
    db.commit()

    orchestrator.run_turn(db, case, current_user)
    db.refresh(case)
    return serialize_case_detail(db, case)


@router.post("/{case_id}/followup")
def trigger_followup(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "followup:request")
    return trigger_autonomous_followup(db, case_id, current_user)


@router.post("/{case_id}/followups/{followup_id}/respond")
def respond_to_followup(
    case_id: str,
    followup_id: str,
    payload: FollowUpRespondRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:reply")
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.case_id == case_id).first()
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    fu.status = "responded"
    fu.response_text = payload.response_text
    fu.responded_at = datetime.now(timezone.utc)
    db.commit()
    return {"followup_id": fu.id, "status": fu.status}


@router.post("/{case_id}/validate")
def validate_case(
    case_id: str,
    payload: ValidationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:validate")
    return validate_case_resolution(
        db, case_id, current_user, payload.resolved_satisfactorily, payload.notes
    )
