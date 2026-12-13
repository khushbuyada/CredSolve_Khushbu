"""Ownership & lifecycle engine: PR merge, post-delivery validation, reopen, follow-ups."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import (
    AuditLog,
    Case,
    FeedbackRecord,
    FollowUp,
    KnowledgeEntry,
    Message,
    PullRequest,
    Ticket,
    User,
)


def review_pull_request(
    db: Session,
    pr_id: str,
    reviewer: User,
    decision: str,
    comment: str = "",
) -> dict:
    pr = db.query(PullRequest).filter(PullRequest.id == pr_id).first()
    if not pr:
        raise HTTPException(status_code=404, detail="Pull Request not found")

    case = db.query(Case).filter(Case.id == pr.case_id).first()

    if decision == "approve_and_merge":
        if not pr.test_passed:
            raise HTTPException(status_code=400, detail="Cannot merge PR with failing tests.")

        rel = pr.target_file.replace("sandbox_app/", "", 1)
        shadow_file = settings.shadow_sandboxes_dir / pr.case_id / "sandbox_app" / rel
        prod_file = settings.sandbox_dir / rel
        if shadow_file.exists():
            shutil.copy2(shadow_file, prod_file)

        pr.status = "merged"
        pr.reviewed_by = reviewer.name
        pr.review_comment = comment or "Approved and merged after sandbox pytest verification."

        if case:
            case.status = "validation_pending"
            case.assigned_role = "ops_user"

        fu = FollowUp(
            id=f"FU-{uuid.uuid4().hex[:6].upper()}",
            case_id=pr.case_id,
            target_role="ops_user",
            target_user="Requester",
            message=f"PR {pr.id} has been merged. Please validate that the issue is resolved in FinCollect.",
            reason="Post-delivery validation",
            status="pending",
        )
        db.add(fu)
        db.add(
            KnowledgeEntry(
                id=f"KB-{uuid.uuid4().hex[:8].upper()}",
                kind="resolved_bug",
                title=f"Resolved: {case.title if case else pr.target_file}",
                summary=pr.summary,
                content=f"PR {pr.id} merged into {pr.target_file}.\nDiff:\n{pr.diff_text}",
                tags_json=json.dumps(["resolved_bug", pr.target_file]),
                source_case_id=pr.case_id,
            )
        )
        db.add(
            Message(
                case_id=pr.case_id,
                sender_type="system",
                sender_id=reviewer.id,
                sender_name=reviewer.name,
                sender_role=reviewer.role,
                content=(
                    f"Pull Request **{pr.id}** approved & merged by {reviewer.name}. "
                    f"Case moved to `validation_pending` — awaiting requester confirmation."
                ),
            )
        )
    else:
        pr.status = "rejected"
        pr.reviewed_by = reviewer.name
        pr.review_comment = comment or "Rejected during engineering review."
        if case:
            case.status = "escalated"
            case.blocker_reason = f"PR {pr.id} rejected: {pr.review_comment}"

        db.add(
            FeedbackRecord(
                id=f"FB-{uuid.uuid4().hex[:6].upper()}",
                case_id=pr.case_id,
                submitted_by=reviewer.name,
                feedback_type="fix_rejected",
                expected_value="Approved engineering fix",
                actual_value=pr.summary,
                notes=pr.review_comment,
                applied_to_kb=True,
            )
        )
        db.add(
            KnowledgeEntry(
                id=f"KB-{uuid.uuid4().hex[:8].upper()}",
                kind="feedback_correction",
                title=f"Rejected Fix Feedback ({pr.id})",
                summary=pr.review_comment,
                content=f"Rejected PR {pr.id} for {pr.target_file}: {pr.review_comment}",
                tags_json=json.dumps(["feedback", "rejected_pr"]),
                source_case_id=pr.case_id,
            )
        )
        db.add(
            Message(
                case_id=pr.case_id,
                sender_type="system",
                sender_id=reviewer.id,
                sender_name=reviewer.name,
                sender_role=reviewer.role,
                content=f"Pull Request **{pr.id}** rejected by {reviewer.name}: {pr.review_comment}",
            )
        )

    db.add(
        AuditLog(
            case_id=pr.case_id,
            actor_id=reviewer.id,
            actor_role=reviewer.role,
            action=f"pr_{decision}",
            input_summary=f"pr_id={pr.id}",
            output_summary=f"status={pr.status}",
            status="success",
        )
    )
    db.commit()
    return {"pr_id": pr.id, "status": pr.status, "case_status": case.status if case else None}


def validate_case_resolution(
    db: Session,
    case_id: str,
    actor: User,
    resolved_satisfactorily: bool,
    notes: str = "",
) -> dict:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if resolved_satisfactorily:
        case.status = "resolved"
        case.blocker_reason = None
        for t in db.query(Ticket).filter(Ticket.case_id == case_id).all():
            t.status = "done"
        for fu in db.query(FollowUp).filter(FollowUp.case_id == case_id, FollowUp.status == "pending").all():
            fu.status = "closed"
            fu.response_text = notes or "Validated as resolved"
            fu.responded_at = datetime.now(timezone.utc)
        msg_text = f"Resolution **validated** by {actor.name}. Case closed as `resolved`."
    else:
        case.status = "reopened"
        case.reopen_count = (case.reopen_count or 0) + 1
        case.blocker_reason = notes or "Requester reported problem persists after delivery."
        for t in db.query(Ticket).filter(Ticket.case_id == case_id).all():
            t.status = "reopened"
        msg_text = f"Issue **reopened** (#{case.reopen_count}) by {actor.name}: {case.blocker_reason}"

    db.add(
        Message(
            case_id=case_id,
            sender_type="system",
            sender_id=actor.id,
            sender_name=actor.name,
            sender_role=actor.role,
            content=msg_text,
        )
    )
    db.add(
        AuditLog(
            case_id=case_id,
            actor_id=actor.id,
            actor_role=actor.role,
            action="case_validation",
            input_summary=f"resolved={resolved_satisfactorily}",
            output_summary=f"new_status={case.status} reopen_count={case.reopen_count}",
            status="success",
        )
    )
    db.commit()
    return {"case_id": case.id, "status": case.status, "reopen_count": case.reopen_count}


def trigger_autonomous_followup(db: Session, case_id: str, actor: User) -> dict:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    role_map = {
        "awaiting_info": ("ops_user", "Requester", "Awaiting your clarification to proceed with resolution."),
        "conflict_blocked": ("product_manager", "Product Manager", "Action required: resolve conflicting stakeholder requirements."),
        "awaiting_approval": ("product_manager", "Product Manager", "PRD is ready and awaiting stakeholder sign-off."),
        "pr_ready": ("engineer", "Staff Engineer", "Verified Pull Request awaiting human code review & merge."),
        "escalated": ("engineer", "Staff Engineer", "Escalated issue awaiting engineering investigation."),
        "validation_pending": ("ops_user", "Requester", "Fix delivered — please validate whether the issue is resolved."),
    }
    target_role, target_user, msg = role_map.get(
        case.status, ("ops_user", "Stakeholder", f"Status check on case in '{case.status}' state.")
    )
    fu = FollowUp(
        id=f"FU-{uuid.uuid4().hex[:6].upper()}",
        case_id=case_id,
        target_role=target_role,
        target_user=target_user,
        message=msg,
        reason=f"Autonomous follow-up for status={case.status}",
        status="pending",
    )
    db.add(fu)
    db.add(
        Message(
            case_id=case_id,
            sender_type="ai",
            sender_id="resolvr-ai",
            sender_name="Resolvr AI (Follow-Up)",
            sender_role="ai_agent",
            content=f"**Autonomous Follow-Up Sent** -> `{target_user}` ({target_role}): {msg}",
        )
    )
    db.add(
        AuditLog(
            case_id=case_id,
            actor_id=actor.id,
            actor_role=actor.role,
            action="autonomous_followup",
            input_summary=f"status={case.status}",
            output_summary=f"followup_id={fu.id} target={target_role}",
            status="success",
        )
    )
    db.commit()
    return {"followup_id": fu.id, "target_role": target_role, "message": msg}
