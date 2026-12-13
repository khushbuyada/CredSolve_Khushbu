"""Observability, audit trail, latency/cost telemetry, and FinCollect sandbox inspection routes."""

from __future__ import annotations

import shutil
import subprocess
import sys
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db import get_db
from backend.llm import get_llm_provider
from backend.models import AuditLog, Case, PullRequest, Ticket, User
from backend.rbac import get_current_user, require_permission

router = APIRouter(prefix="/api", tags=["observability"])

BASELINE_DASHBOARD = '''"""FinCollect Collection Dashboard Service.

Provides daily collection totals by IST calendar date and optional region.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sandbox_app.db import get_connection, init_sandbox_db

IST = timezone(timedelta(hours=5, minutes=30))


def get_collection_summary(
    date_str: str,
    region: str | None = None,
    db_path: Path | None = None,
) -> dict:
    """Return collection summary for a given YYYY-MM-DD date.

    BUG (intentional for Scenario 1 investigation):
    1. Filters by UTC prefix `paid_at_utc LIKE '<date_str>%'` instead of converting
       the IST calendar day [00:00 IST, 23:59:59 IST] to UTC bounds.
    2. Includes REVERSED payments in `total_collected` instead of filtering `status = 'SETTLED'`.
    """
    init_sandbox_db(db_path)
    conn = get_connection(db_path)
    try:
        query = (
            "SELECT id, amount, status, region, paid_at_utc "
            "FROM payments WHERE paid_at_utc LIKE ?"
        )
        params: list = [f"{date_str}%"]
        if region:
            query += " AND region = ?"
            params.append(region)

        rows = conn.execute(query, params).fetchall()
        total_collected = sum(float(r["amount"]) for r in rows)
        return {
            "date": date_str,
            "region": region or "ALL",
            "total_collected": total_collected,
            "payment_count": len(rows),
            "currency": "INR",
        }
    finally:
        conn.close()
'''


@router.get("/observability/summary")
def observability_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "observability:read")
    cases = db.query(Case).all()
    logs = db.query(AuditLog).all()
    provider = get_llm_provider()

    by_cls: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for c in cases:
        by_cls[c.classification] = by_cls.get(c.classification, 0) + 1
        by_status[c.status] = by_status.get(c.status, 0) + 1

    tool_calls = [l for l in logs if l.action == "tool_call"]
    denied = [l for l in logs if l.status == "denied"]
    errors = [l for l in logs if l.status == "error"]

    return {
        "active_provider": provider.mode,
        "active_model": provider.model_name,
        "total_cases": len(cases),
        "by_classification": by_cls,
        "by_status": by_status,
        "total_tokens": sum(c.total_tokens or 0 for c in cases),
        "total_cost_usd": round(sum(c.total_cost_usd or 0.0 for c in cases), 6),
        "avg_latency_ms": round(sum(c.total_latency_ms or 0 for c in cases) / max(1, len(cases))),
        "total_tool_calls": len(tool_calls),
        "rbac_denials": len(denied),
        "error_events": len(errors),
        "open_prs": db.query(PullRequest).filter(PullRequest.status == "pending_review").count(),
        "open_tickets": db.query(Ticket).filter(Ticket.status != "done").count(),
    }


@router.get("/observability/logs")
def list_audit_logs(
    limit: int = 80,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "observability:read")
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "case_id": l.case_id,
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
    ]


@router.get("/sandbox/status")
def sandbox_status(current_user: User = Depends(get_current_user)):
    from sandbox_app.dashboard_service import get_collection_summary
    from sandbox_app.db import get_connection, init_sandbox_db
    from sandbox_app.dialer_service import load_calling_policy

    db_path = init_sandbox_db()
    summary = get_collection_summary("2026-12-12", region="West", db_path=db_path)
    conn = get_connection(db_path)
    wa_rows = [dict(r) for r in conn.execute("SELECT * FROM whatsapp_queue").fetchall()]
    agents = [dict(r) for r in conn.execute("SELECT * FROM agents").fetchall()]
    conn.close()

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "sandbox_app/tests", "-q", "--tb=no"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return {
        "dashboard_sample_west": summary,
        "calling_policy": load_calling_policy(),
        "whatsapp_queue": wa_rows,
        "agents": agents,
        "pytest_summary": (proc.stdout + proc.stderr).strip(),
        "all_tests_passing": proc.returncode == 0,
    }


@router.post("/sandbox/reset")
def reset_sandbox(current_user: User = Depends(get_current_user)):
    from sandbox_app.db import init_sandbox_db

    (settings.sandbox_dir / "dashboard_service.py").write_text(BASELINE_DASHBOARD, encoding="utf-8")
    init_sandbox_db(reset=True)
    if settings.shadow_sandboxes_dir.exists():
        for p in settings.shadow_sandboxes_dir.iterdir():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
    return {"reset": True, "message": "FinCollect sandbox restored to baseline state."}
