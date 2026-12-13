"""Workflow tools: PRD versioning, conflict flagging, tickets, escalation, follow-ups."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.models import Case, ConflictRecord, FollowUp, PRDDocument, PRDVersion, Ticket
from backend.tools.registry import ToolRegistry, ToolSpec


def tool_update_prd(
    db: Session,
    case_id: str | None,
    title: str,
    prd_content: dict[str, Any],
    change_summary: str,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    prd = db.query(PRDDocument).filter(PRDDocument.case_id == case_id).first()
    if not prd:
        prd_id = f"PRD-{case_id.replace('CASE-', '')}"
        prd = PRDDocument(
            id=prd_id,
            case_id=case_id,
            title=title,
            current_version=1,
            status="awaiting_approval",
        )
        db.add(prd)
        db.flush()
        version = 1
    else:
        version = prd.current_version + 1
        prd.current_version = version
        prd.title = title
        if prd.status != "conflict_blocked":
            prd.status = "awaiting_approval"

    db.add(
        PRDVersion(
            prd_id=prd.id,
            version=version,
            content_json=json.dumps(prd_content, indent=2),
            change_summary=change_summary,
            author_type="ai_pm",
        )
    )
    db.commit()
    return {"ok": True, "prd_id": prd.id, "version": version, "status": prd.status}


def tool_flag_conflict(
    db: Session,
    case_id: str | None,
    field_path: str,
    stakeholder_a: str,
    position_a: str,
    stakeholder_b: str,
    position_b: str,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    prd = db.query(PRDDocument).filter(PRDDocument.case_id == case_id).first()
    conflict_id = f"CONF-{uuid.uuid4().hex[:6].upper()}"
    conflict = ConflictRecord(
        id=conflict_id,
        case_id=case_id,
        prd_id=prd.id if prd else None,
        field_path=field_path,
        stakeholder_a=stakeholder_a,
        position_a=position_a,
        stakeholder_b=stakeholder_b,
        position_b=position_b,
        status="open",
    )
    db.add(conflict)
    if prd:
        prd.status = "conflict_blocked"
    case = db.query(Case).filter(Case.id == case_id).first()
    if case:
        case.status = "conflict_blocked"
        case.blocker_reason = f"Stakeholder conflict on '{field_path}' ({stakeholder_a} vs {stakeholder_b})"
    db.commit()
    return {"ok": True, "conflict_id": conflict_id, "prd_id": prd.id if prd else None}


def tool_create_ticket(
    db: Session,
    case_id: str | None,
    title: str,
    description: str,
    ticket_type: str = "engineering_story",
    priority: str = "P2",
    assignee_role: str = "engineer",
    acceptance_criteria: list[str] | None = None,
    prd_id: str | None = None,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    tkt = Ticket(
        id=ticket_id,
        case_id=case_id,
        prd_id=prd_id,
        title=title,
        description=description,
        ticket_type=ticket_type,
        priority=priority,
        status="open",
        assignee_role=assignee_role,
        acceptance_criteria_json=json.dumps(acceptance_criteria or []),
    )
    db.add(tkt)
    db.commit()
    return {"ok": True, "ticket_id": ticket_id, "status": tkt.status}


def tool_escalate_case(
    db: Session,
    case_id: str | None,
    reason: str,
    investigation_dossier: str,
    priority: str = "P1",
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    ticket_id = f"ESC-{uuid.uuid4().hex[:6].upper()}"
    tkt = Ticket(
        id=ticket_id,
        case_id=case_id,
        title=f"[ESCALATION] {reason[:160]}",
        description=investigation_dossier,
        ticket_type="bug_escalation",
        priority=priority,
        status="open",
        assignee_role="engineer",
        acceptance_criteria_json=json.dumps(["Root cause verified", "Regression tests passing"]),
        blocker=reason,
    )
    db.add(tkt)
    case = db.query(Case).filter(Case.id == case_id).first()
    if case:
        case.status = "escalated"
        case.assigned_role = "engineer"
        case.blocker_reason = reason
    db.commit()
    return {"ok": True, "ticket_id": ticket_id, "escalated": True}


def tool_request_followup(
    db: Session,
    case_id: str | None,
    target_role: str,
    target_user: str,
    message: str,
    reason: str,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    fu_id = f"FU-{uuid.uuid4().hex[:6].upper()}"
    fu = FollowUp(
        id=fu_id,
        case_id=case_id,
        target_role=target_role,
        target_user=target_user,
        message=message,
        reason=reason,
        status="pending",
    )
    db.add(fu)
    db.commit()
    return {"ok": True, "followup_id": fu_id, "status": "pending"}


def register_workflow_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="update_prd",
            description="Create or create a new version of a structured PRD document for a product requirement.",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "prd_content": {"type": "object"},
                    "change_summary": {"type": "string"},
                },
                "required": ["title", "prd_content", "change_summary"],
            },
            permission="tool:update_prd",
            fn=tool_update_prd,
        )
    )
    registry.register(
        ToolSpec(
            name="flag_conflict",
            description="Record contradictory stakeholder requirements without overwriting prior agreed decisions.",
            parameters={
                "type": "object",
                "properties": {
                    "field_path": {"type": "string"},
                    "stakeholder_a": {"type": "string"},
                    "position_a": {"type": "string"},
                    "stakeholder_b": {"type": "string"},
                    "position_b": {"type": "string"},
                },
                "required": ["field_path", "stakeholder_a", "position_a", "stakeholder_b", "position_b"],
            },
            permission="tool:flag_conflict",
            fn=tool_flag_conflict,
        )
    )
    registry.register(
        ToolSpec(
            name="create_ticket",
            description="Create an actionable engineering or config ticket linked to a case/PRD.",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "ticket_type": {"type": "string"},
                    "priority": {"type": "string"},
                    "assignee_role": {"type": "string"},
                    "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
                    "prd_id": {"type": "string"},
                },
                "required": ["title", "description"],
            },
            permission="tool:create_ticket",
            fn=tool_create_ticket,
        )
    )
    registry.register(
        ToolSpec(
            name="escalate_case",
            description="Escalate an unresolved or test-failing bug to an engineer with a complete investigation dossier.",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {"type": "string"},
                    "investigation_dossier": {"type": "string"},
                    "priority": {"type": "string", "default": "P1"},
                },
                "required": ["reason", "investigation_dossier"],
            },
            permission="tool:escalate_case",
            fn=tool_escalate_case,
        )
    )
    registry.register(
        ToolSpec(
            name="request_followup",
            description="Create a tracked follow-up request to a stakeholder or role.",
            parameters={
                "type": "object",
                "properties": {
                    "target_role": {"type": "string"},
                    "target_user": {"type": "string"},
                    "message": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["target_role", "target_user", "message", "reason"],
            },
            permission="tool:request_followup",
            fn=tool_request_followup,
        )
    )
