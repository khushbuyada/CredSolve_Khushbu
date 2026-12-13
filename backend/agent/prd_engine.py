"""PRD versioning, stakeholder conflict resolution, and ticket generation engine."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.models import (
    AuditLog,
    Case,
    ConflictRecord,
    FollowUp,
    KnowledgeEntry,
    Message,
    PRDDocument,
    PRDVersion,
    Ticket,
    User,
)


def approve_prd(db: Session, prd_id: str, approver: User) -> dict:
    prd = db.query(PRDDocument).filter(PRDDocument.id == prd_id).first()
    if not prd:
        raise HTTPException(status_code=404, detail="PRD not found")

    open_conflicts = (
        db.query(ConflictRecord)
        .filter(ConflictRecord.case_id == prd.case_id, ConflictRecord.status == "open")
        .all()
    )
    if open_conflicts or prd.status == "conflict_blocked":
        raise HTTPException(
            status_code=409,
            detail="Cannot approve PRD while open stakeholder conflicts exist.",
        )

    latest_v = (
        db.query(PRDVersion)
        .filter(PRDVersion.prd_id == prd.id, PRDVersion.version == prd.current_version)
        .first()
    )
    content = json.loads(latest_v.content_json) if latest_v else {}

    prd.status = "approved"
    prd.approved_by = approver.name
    prd.approved_at = datetime.now(timezone.utc)

    # Create actionable engineering tickets from PRD
    criteria = content.get("acceptance_criteria", ["Implementation matches approved PRD"])
    tkt_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    tkt = Ticket(
        id=tkt_id,
        case_id=prd.case_id,
        prd_id=prd.id,
        title=f"[PRD v{prd.current_version}] Implement: {prd.title}",
        description=(
            f"{content.get('proposed_solution', content.get('problem_statement', ''))}\n\n"
            f"Metrics: {', '.join(content.get('success_metrics', []))}"
        ),
        ticket_type="engineering_story",
        priority="P1",
        status="open",
        assignee_role="engineer",
        acceptance_criteria_json=json.dumps(criteria),
    )
    db.add(tkt)

    case = db.query(Case).filter(Case.id == prd.case_id).first()
    if case:
        case.status = "in_progress"
        case.assigned_role = "engineer"

    db.add(
        Message(
            case_id=prd.case_id,
            sender_type="system",
            sender_id=approver.id,
            sender_name=approver.name,
            sender_role=approver.role,
            content=(
                f"PRD **{prd.id} (v{prd.current_version})** approved by {approver.name} ({approver.role}). "
                f"Generated engineering ticket **{tkt_id}**."
            ),
        )
    )
    db.add(
        KnowledgeEntry(
            id=f"KB-{uuid.uuid4().hex[:8].upper()}",
            kind="historical_prd",
            title=prd.title,
            summary=f"Approved PRD {prd.id} v{prd.current_version}",
            content=json.dumps(content),
            tags_json=json.dumps(["prd", "approved"]),
            source_case_id=prd.case_id,
        )
    )
    db.add(
        AuditLog(
            case_id=prd.case_id,
            actor_id=approver.id,
            actor_role=approver.role,
            action="prd_approved",
            input_summary=f"prd_id={prd.id} v={prd.current_version}",
            output_summary=f"created ticket {tkt_id}",
            status="success",
        )
    )
    db.commit()
    return {"prd_id": prd.id, "status": prd.status, "ticket_id": tkt_id}


def resolve_conflict(
    db: Session,
    conflict_id: str,
    resolver: User,
    chosen_position: str,
    resolution_notes: str,
) -> dict:
    conflict = db.query(ConflictRecord).filter(ConflictRecord.id == conflict_id).first()
    if not conflict:
        raise HTTPException(status_code=404, detail="Conflict record not found")
    if conflict.status == "resolved":
        raise HTTPException(status_code=400, detail="Conflict is already resolved")

    conflict.status = "resolved"
    conflict.resolved_by = resolver.name
    conflict.resolved_at = datetime.now(timezone.utc)
    conflict.resolution_notes = f"[{chosen_position}] {resolution_notes}"

    prd = db.query(PRDDocument).filter(PRDDocument.case_id == conflict.case_id).first()
    new_version = None
    if prd:
        latest_v = (
            db.query(PRDVersion)
            .filter(PRDVersion.prd_id == prd.id, PRDVersion.version == prd.current_version)
            .first()
        )
        content = json.loads(latest_v.content_json) if latest_v else {}
        if chosen_position.upper() == "A":
            resolved_rule = conflict.position_a
        elif chosen_position.upper() == "B":
            resolved_rule = conflict.position_b
        else:
            resolved_rule = resolution_notes

        content["pii_policy"] = resolved_rule
        content["conflict_resolution_record"] = {
            "conflict_id": conflict.id,
            "resolved_by": resolver.name,
            "chosen": chosen_position,
            "notes": resolution_notes,
        }
        new_version = prd.current_version + 1
        prd.current_version = new_version
        prd.status = "awaiting_approval"
        db.add(
            PRDVersion(
                prd_id=prd.id,
                version=new_version,
                content_json=json.dumps(content, indent=2),
                change_summary=f"Resolved conflict {conflict.id} ({chosen_position}): {resolution_notes}",
                author_type="human_resolution",
            )
        )

    case = db.query(Case).filter(Case.id == conflict.case_id).first()
    if case:
        case.blocker_reason = None
        case.status = "awaiting_approval"

    db.add(
        Message(
            case_id=conflict.case_id,
            sender_type="system",
            sender_id=resolver.id,
            sender_name=resolver.name,
            sender_role=resolver.role,
            content=(
                f"Conflict **{conflict.id}** resolved by {resolver.name} (`{chosen_position}`): {resolution_notes}. "
                + (f"PRD updated to **v{new_version}** (prior version preserved)." if new_version else "")
            ),
        )
    )
    db.add(
        AuditLog(
            case_id=conflict.case_id,
            actor_id=resolver.id,
            actor_role=resolver.role,
            action="conflict_resolved",
            input_summary=f"conflict_id={conflict.id} choice={chosen_position}",
            output_summary=f"prd_version={new_version}",
            status="success",
        )
    )
    db.commit()
    return {"conflict_id": conflict.id, "status": "resolved", "prd_version": new_version}
