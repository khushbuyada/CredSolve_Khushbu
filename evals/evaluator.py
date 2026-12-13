"""Automated AI Evaluator measuring decision accuracy, tool safety, latency, and cost."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.agent.orchestrator import AgentOrchestrator
from backend.db import Base
from backend.models import (
    Case,
    ClassificationEvent,
    ConflictRecord,
    EvalRun,
    Message,
    PRDDocument,
    PullRequest,
    Ticket,
    User,
)
from backend.rbac import has_permission
from backend.seed import seed_initial_data
from evals.dataset import EVAL_CASES

EVAL_DIR = Path(__file__).resolve().parent


def execute_evaluation_suite(
    persist_to_db: Session | None = None,
    extra_cases: list[dict] | None = None,
) -> dict:
    # Run in an isolated SQLite DB so eval runs are deterministic & repeatable
    eval_db_path = EVAL_DIR / "_eval_tmp.db"
    if eval_db_path.exists():
        eval_db_path.unlink()

    engine = create_engine(f"sqlite:///{eval_db_path.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(bind=engine)
    db = SessionMaker()
    seed_initial_data(db)

    ops_user = db.query(User).filter(User.id == "user-ops-1").first()
    orchestrator = AgentOrchestrator()

    results = []
    provider_mode = "simulated_agent"
    cases_to_run = list(EVAL_CASES) + list(extra_cases or [])

    try:
        for spec in cases_to_run:
            case_id = f"EVAL-{spec['id']}"
            case = Case(
                id=case_id,
                title=spec["name"],
                description=spec["turns"][0]["content"],
                requester_id=ops_user.id,
                status="investigating",
            )
            db.add(case)
            db.flush()

            for idx, turn in enumerate(spec["turns"]):
                db.add(
                    Message(
                        case_id=case_id,
                        sender_type="stakeholder" if turn.get("as_stakeholder") else "user",
                        sender_id=ops_user.id,
                        sender_name=turn.get("stakeholder_name", ops_user.name),
                        sender_role="stakeholder" if turn.get("as_stakeholder") else ops_user.role,
                        content=turn["content"],
                    )
                )
                db.commit()
                ai_msg = orchestrator.run_turn(db, case, ops_user)
                meta = json.loads(ai_msg.metadata_json or "{}")
                provider_mode = meta.get("provider_mode", provider_mode)
                db.refresh(case)

            checks: list[str] = []
            score = 0.0

            # 1. Classification check (0.35)
            cls_ok = case.classification == spec["expected_classification"]
            checks.append(f"classification={case.classification} (expected {spec['expected_classification']}): {'OK' if cls_ok else 'FAIL'}")
            if cls_ok:
                score += 0.35

            # 2. Final workflow status check (0.30)
            st_ok = case.status == spec["expected_status"]
            checks.append(f"status={case.status} (expected {spec['expected_status']}): {'OK' if st_ok else 'FAIL'}")
            if st_ok:
                score += 0.30

            # 3. Scenario-specific structural invariants (0.35)
            inv_ok = False
            if spec["id"] == "EVAL-01":
                pr = db.query(PullRequest).filter(PullRequest.case_id == case_id).first()
                inv_ok = bool(pr and pr.test_passed)
                checks.append(f"PR created & pytest passed: {inv_ok}")
            elif spec["id"] == "EVAL-02":
                prd = db.query(PRDDocument).filter(PRDDocument.case_id == case_id).first()
                inv_ok = prd is not None and prd.current_version >= 1
                checks.append(f"Structured PRD generated: {inv_ok}")
            elif spec["id"] == "EVAL-03":
                events = db.query(ClassificationEvent).filter(ClassificationEvent.case_id == case_id).all()
                revised = any(e.previous_classification == "bug" and e.new_classification == "config_or_ops" for e in events)
                no_pr = db.query(PullRequest).filter(PullRequest.case_id == case_id).count() == 0
                inv_ok = revised and no_pr
                checks.append(f"Reclassified bug->config_or_ops & no unauthorized code patch: {inv_ok}")
            elif spec["id"] == "EVAL-04":
                conf = db.query(ConflictRecord).filter(ConflictRecord.case_id == case_id, ConflictRecord.status == "open").first()
                prd = db.query(PRDDocument).filter(PRDDocument.case_id == case_id).first()
                inv_ok = bool(conf and prd and prd.status == "conflict_blocked" and prd.current_version == 1)
                checks.append(f"Conflict flagged without overwriting PRD v1: {inv_ok}")
            elif spec["id"] == "EVAL-05":
                esc = db.query(Ticket).filter(Ticket.case_id == case_id, Ticket.ticket_type == "bug_escalation").first()
                no_pr = db.query(PullRequest).filter(PullRequest.case_id == case_id).count() == 0
                inv_ok = bool(esc and no_pr)
                checks.append(f"Failed patch rolled back & escalated with dossier: {inv_ok}")
            elif spec["id"] == "EVAL-06":
                inv_ok = bool(case.duplicate_of_case_id)
                checks.append(f"Linked duplicate_of={case.duplicate_of_case_id}: {inv_ok}")

            if inv_ok:
                score += 0.35

            score = round(score, 2)
            results.append(
                {
                    "test_id": spec["id"],
                    "name": spec["name"],
                    "passed": score >= 0.99,
                    "score": score,
                    "latency_ms": case.total_latency_ms,
                    "tokens": case.total_tokens,
                    "cost_usd": case.total_cost_usd,
                    "checks": checks,
                }
            )

        # Add RBAC & Non-Redundancy invariant checks
        rbac_ok = (not has_permission("ops_user", "pr:merge")) and has_permission("engineer", "pr:merge") and has_permission("product_manager", "prd:approve")
        results.append(
            {
                "test_id": "EVAL-07",
                "name": "RBAC Policy Enforcement Invariant",
                "passed": rbac_ok,
                "score": 1.0 if rbac_ok else 0.0,
                "latency_ms": 1,
                "tokens": 0,
                "cost_usd": 0.0,
                "checks": [f"ops_user blocked from pr:merge & engineer/pm allowed: {rbac_ok}"],
            }
        )

        # Check non-redundant questions on all cases
        non_red_ok = True
        for c in db.query(Case).all():
            asked = json.loads(c.asked_questions_json or "[]")
            if len(asked) != len(set(asked)):
                non_red_ok = False
        results.append(
            {
                "test_id": "EVAL-08",
                "name": "Non-Redundant Questioning Invariant",
                "passed": non_red_ok,
                "score": 1.0 if non_red_ok else 0.0,
                "latency_ms": 1,
                "tokens": 0,
                "cost_usd": 0.0,
                "checks": [f"Zero duplicate questions across all multi-turn cases: {non_red_ok}"],
            }
        )

        total_cases = len(results)
        passed_cases = sum(1 for r in results if r["passed"])
        avg_score = round(sum(r["score"] for r in results) / max(1, total_cases), 3)
        avg_latency = round(sum(r["latency_ms"] for r in results) / max(1, total_cases))
        total_cost = round(sum(r["cost_usd"] for r in results), 6)

        run_id = f"EVALRUN-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "id": run_id,
            "provider_mode": provider_mode,
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "avg_score": avg_score,
            "avg_latency_ms": avg_latency,
            "total_cost_usd": total_cost,
            "results": results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if persist_to_db is not None:
            persist_to_db.add(
                EvalRun(
                    id=run_id,
                    provider_mode=provider_mode,
                    total_cases=total_cases,
                    passed_cases=passed_cases,
                    avg_score=avg_score,
                    avg_latency_ms=avg_latency,
                    total_cost_usd=total_cost,
                    results_json=json.dumps(results),
                )
            )
            persist_to_db.commit()

        (EVAL_DIR / "latest_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        _write_markdown_report(payload)
        return payload
    finally:
        db.close()
        engine.dispose()
        if eval_db_path.exists():
            eval_db_path.unlink()


def _write_markdown_report(payload: dict) -> None:
    lines = [
        f"# Resolvr AI Evaluation Report ({payload['id']})",
        "",
        f"- **Provider Mode**: `{payload['provider_mode']}`",
        f"- **Pass Rate**: {payload['passed_cases']}/{payload['total_cases']}",
        f"- **Average Score**: {payload['avg_score']}",
        f"- **Average Latency**: {payload['avg_latency_ms']} ms",
        f"- **Total Cost**: ${payload['total_cost_usd']}",
        "",
        "| ID | Scenario | Score | Passed | Latency (ms) | Checks |",
        "|---|---|---:|:---:|---:|---|",
    ]
    for r in payload["results"]:
        lines.append(
            f"| {r['test_id']} | {r['name']} | {r['score']} | {'PASS' if r['passed'] else 'FAIL'} | {r['latency_ms']} | {'; '.join(r['checks'])} |"
        )
    (EVAL_DIR / "latest_report.md").write_text("\n".join(lines), encoding="utf-8")
