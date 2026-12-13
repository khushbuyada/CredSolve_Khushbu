"""Observability, dynamic runtime LLM settings, sandbox explorer, and scenario discovery routes."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.config import ROOT_DIR, settings
from backend.db import get_db
from backend.llm import get_llm_provider
from backend.models import AuditLog, Case, PullRequest, Ticket, User
from backend.rbac import get_current_user, require_permission

router = APIRouter(prefix="/api", tags=["observability"])


class LLMSettingsUpdate(BaseModel):
    llm_provider: str | None = None
    openai_model: str | None = None
    gemini_model: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    max_agent_steps: int | None = None


class SandboxSimulateRequest(BaseModel):
    scenario: str
    params: dict = {}


@router.get("/scenarios")
def list_dynamic_scenarios(current_user: User = Depends(get_current_user)):
    """Serve scenario templates dynamically from eval dataset + live sandbox capabilities."""
    from evals.dataset import EVAL_CASES

    scenarios = []
    for item in EVAL_CASES[:5]:
        scenarios.append(
            {
                "id": item["id"],
                "tag": f"{item['expected_classification']} -> {item['expected_status']}",
                "label": item["name"],
                "title": item["name"].split(": ", 1)[-1],
                "description": item["turns"][0]["content"],
                "suggested_followup": item["turns"][1]["content"] if len(item["turns"]) > 1 else None,
            }
        )
    return scenarios


@router.get("/settings/llm")
def get_llm_settings(current_user: User = Depends(get_current_user)):
    provider = get_llm_provider()
    return {
        "llm_provider": settings.llm_provider,
        "active_mode": provider.mode,
        "active_model": provider.model_name,
        "openai_model": settings.openai_model,
        "gemini_model": settings.gemini_model,
        "max_agent_steps": settings.max_agent_steps,
        "has_openai_key": bool(settings.openai_api_key),
        "has_gemini_key": bool(settings.gemini_api_key),
    }


@router.post("/settings/llm")
def update_llm_settings(
    payload: LLMSettingsUpdate,
    current_user: User = Depends(get_current_user),
):
    if payload.llm_provider is not None:
        settings.llm_provider = payload.llm_provider
    if payload.openai_model is not None:
        settings.openai_model = payload.openai_model
    if payload.gemini_model is not None:
        settings.gemini_model = payload.gemini_model
    if payload.openai_api_key is not None and payload.openai_api_key.strip():
        settings.openai_api_key = payload.openai_api_key.strip()
    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        settings.gemini_api_key = payload.gemini_api_key.strip()
    if payload.max_agent_steps is not None:
        settings.max_agent_steps = max(2, min(15, payload.max_agent_steps))

    provider = get_llm_provider()
    return {
        "llm_provider": settings.llm_provider,
        "active_mode": provider.mode,
        "active_model": provider.model_name,
        "max_agent_steps": settings.max_agent_steps,
        "has_openai_key": bool(settings.openai_api_key),
        "has_gemini_key": bool(settings.gemini_api_key),
    }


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
    """Dynamically inspect all FinCollect DB tables, configs, logs, and test status."""
    from sandbox_app.db import init_sandbox_db

    db_path = init_sandbox_db()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    tables_data: dict[str, list[dict]] = {}
    try:
        tbls = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        for t in tbls:
            tables_data[t] = [dict(r) for r in conn.execute(f"SELECT * FROM {t} LIMIT 25").fetchall()]
    finally:
        conn.close()

    configs: dict[str, dict] = {}
    cfg_dir = settings.sandbox_dir / "config"
    if cfg_dir.exists():
        for p in sorted(cfg_dir.glob("*.json")):
            configs[p.name] = json.loads(p.read_text(encoding="utf-8"))

    log_path = settings.sandbox_dir / "logs" / "app.log"
    logs = log_path.read_text(encoding="utf-8").splitlines()[-20:] if log_path.exists() else []

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "sandbox_app/tests", "-q", "--tb=no"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return {
        "tables": tables_data,
        "configs": configs,
        "logs": logs,
        "pytest_summary": (proc.stdout + proc.stderr).strip(),
        "all_tests_passing": proc.returncode == 0,
    }


@router.post("/sandbox/simulate")
def sandbox_simulate(
    payload: SandboxSimulateRequest,
    current_user: User = Depends(get_current_user),
):
    """Run any FinCollect sandbox endpoint dynamically from the UI."""
    from backend.tools.sandbox_tools import tool_reproduce_endpoint

    res = tool_reproduce_endpoint(scenario=payload.scenario, params=payload.params)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Simulation failed"))
    return res


@router.post("/sandbox/reset")
def reset_sandbox(current_user: User = Depends(get_current_user)):
    """Restore sandbox_app cleanly from git HEAD or container baseline and re-initialize DB."""
    from sandbox_app.db import init_sandbox_db

    baseline_dir = ROOT_DIR / "sandbox_baseline"
    if (ROOT_DIR / ".git").exists():
        subprocess.run(
            ["git", "checkout", "HEAD", "--", "sandbox_app/"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=10,
        )
    elif baseline_dir.exists():
        shutil.copytree(baseline_dir, settings.sandbox_dir, dirs_exist_ok=True)
    init_sandbox_db(reset=True)
    if settings.shadow_sandboxes_dir.exists():
        for p in settings.shadow_sandboxes_dir.iterdir():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
    return {"reset": True, "message": "FinCollect sandbox restored to baseline."}
