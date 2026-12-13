"""Engineering Pull Requests and Ticket lifecycle routes."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agent.lifecycle import review_pull_request
from backend.db import get_db
from backend.models import AuditLog, PullRequest, Ticket, User
from backend.rbac import get_current_user, require_permission
from backend.schemas import PRReviewRequest, TicketUpdateRequest

router = APIRouter(prefix="/api", tags=["engineering"])


@router.get("/prs")
def list_pull_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:read")
    prs = db.query(PullRequest).order_by(PullRequest.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "case_id": p.case_id,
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
    ]


@router.post("/prs/{pr_id}/review")
def review_pr_route(
    pr_id: str,
    payload: PRReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "pr:review")
    if payload.decision == "approve_and_merge":
        require_permission(current_user, "pr:merge")
    return review_pull_request(db, pr_id, current_user, payload.decision, payload.comment)


@router.get("/tickets")
def list_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:read")
    tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).all()
    return [
        {
            "id": t.id,
            "case_id": t.case_id,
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
    ]


@router.patch("/tickets/{ticket_id}")
def update_ticket(
    ticket_id: str,
    payload: TicketUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "ticket:update")
    t = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    t.status = payload.status
    t.blocker = payload.blocker
    db.add(
        AuditLog(
            case_id=t.case_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
            action="ticket_updated",
            input_summary=f"ticket_id={t.id} status={payload.status}",
            output_summary=f"blocker={payload.blocker}",
            status="success",
        )
    )
    db.commit()
    return {"id": t.id, "status": t.status, "blocker": t.blocker}
