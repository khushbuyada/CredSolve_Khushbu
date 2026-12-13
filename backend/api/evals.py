"""AI Evaluation execution and dynamic custom benchmark routes."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import EvalRun, User
from backend.rbac import get_current_user, require_permission

router = APIRouter(prefix="/api/evals", tags=["evals"])


class CustomEvalRequest(BaseModel):
    cases: list[dict] | None = None


@router.get("")
def list_eval_runs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "observability:read")
    runs = db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "provider_mode": r.provider_mode,
            "total_cases": r.total_cases,
            "passed_cases": r.passed_cases,
            "avg_score": r.avg_score,
            "avg_latency_ms": r.avg_latency_ms,
            "total_cost_usd": r.total_cost_usd,
            "results": json.loads(r.results_json),
            "created_at": r.created_at,
        }
        for r in runs
    ]


@router.post("/run")
def run_eval_suite(
    payload: CustomEvalRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_permission(current_user, "observability:read")
    from evals.evaluator import execute_evaluation_suite

    extra = payload.cases if payload and payload.cases else None
    return execute_evaluation_suite(persist_to_db=db, extra_cases=extra)
