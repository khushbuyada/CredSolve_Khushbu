"""PRD versioning, approval, and stakeholder conflict resolution routes."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.agent.prd_engine import approve_prd, resolve_conflict
from backend.db import get_db
from backend.models import ConflictRecord, PRDDocument, PRDVersion, User
from backend.rbac import get_current_user, require_permission
from backend.schemas import ConflictResolutionRequest

router = APIRouter(prefix="/api", tags=["prds"])


@router.get("/prds")
def list_prds(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "case:read")
    prds = db.query(PRDDocument).order_by(PRDDocument.updated_at.desc()).all()
    out = []
    for p in prds:
        versions = (
            db.query(PRDVersion)
            .filter(PRDVersion.prd_id == p.id)
            .order_by(PRDVersion.version.desc())
            .all()
        )
        conflicts = db.query(ConflictRecord).filter(ConflictRecord.case_id == p.case_id).all()
        out.append(
            {
                "id": p.id,
                "case_id": p.case_id,
                "title": p.title,
                "current_version": p.current_version,
                "status": p.status,
                "approved_by": p.approved_by,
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
                    }
                    for c in conflicts
                ],
            }
        )
    return out


@router.post("/prds/{prd_id}/approve")
def approve_prd_route(
    prd_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "prd:approve")
    return approve_prd(db, prd_id, current_user)


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict_route(
    conflict_id: str,
    payload: ConflictResolutionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "conflict:resolve")
    return resolve_conflict(
        db, conflict_id, current_user, payload.chosen_position, payload.resolution_notes
    )
