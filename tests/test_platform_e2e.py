"""End-to-end API & Lifecycle tests for Resolvr platform."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.db import Base, SessionLocal, engine
from backend.main import app
from backend.models import (
    AuditLog,
    Case,
    ClassificationEvent,
    ConflictRecord,
    FeedbackRecord,
    FollowUp,
    Message,
    PRDDocument,
    PRDVersion,
    PullRequest,
    Ticket,
)
from backend.seed import seed_initial_data


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for tbl in (
            AuditLog,
            FeedbackRecord,
            FollowUp,
            PullRequest,
            Ticket,
            ConflictRecord,
            PRDVersion,
            PRDDocument,
            ClassificationEvent,
            Message,
            Case,
        ):
            db.query(tbl).delete()
        db.commit()
        seed_initial_data(db)
    finally:
        db.close()

    with TestClient(app) as c:
        c.post("/api/sandbox/reset", headers={"X-User-Id": "user-admin-1"})
        yield c
        c.post("/api/sandbox/reset", headers={"X-User-Id": "user-admin-1"})


def test_scenario1_ambiguous_bug_patch_pr_merge_and_validate(client: TestClient):
    # 1. Ops user reports ambiguous bug
    r1 = client.post(
        "/api/cases",
        headers={"X-User-Id": "user-ops-1"},
        json={"description": "The collection dashboard is showing incorrect numbers."},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    cid = d1["case"]["id"]
    assert d1["case"]["classification"] == "bug"
    assert d1["case"]["status"] == "awaiting_info"
    assert len(d1["pending_questions"]) >= 1

    # 2. Ops user replies with confirmation -> agent patches shadow sandbox, runs pytest, opens PR
    r2 = client.post(
        f"/api/cases/{cid}/messages",
        headers={"X-User-Id": "user-ops-1"},
        json={"content": "West region for 2026-12-12, exclude reversed payments and use IST."},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["case"]["status"] == "pr_ready"
    assert len(d2["pull_requests"]) == 1
    pr = d2["pull_requests"][0]
    assert pr["test_passed"] is True
    assert pr["status"] == "pending_review"

    # 3. RBAC check: ops_user CANNOT merge PR (must return 403)
    r_deny = client.post(
        f"/api/prs/{pr['id']}/review",
        headers={"X-User-Id": "user-ops-1"},
        json={"decision": "approve_and_merge", "comment": "trying to bypass"},
    )
    assert r_deny.status_code == 403

    # 4. Engineer approves & merges PR -> moves to validation_pending
    r_merge = client.post(
        f"/api/prs/{pr['id']}/review",
        headers={"X-User-Id": "user-eng-1"},
        json={"decision": "approve_and_merge", "comment": "LGTM"},
    )
    assert r_merge.status_code == 200
    assert r_merge.json()["status"] == "merged"
    assert r_merge.json()["case_status"] == "validation_pending"

    # 5. Requester reopens first, then validates resolved
    r_reopen = client.post(
        f"/api/cases/{cid}/validate",
        headers={"X-User-Id": "user-ops-1"},
        json={"resolved_satisfactorily": False, "notes": "Double checking North region"},
    )
    assert r_reopen.status_code == 200
    assert r_reopen.json()["status"] == "reopened"
    assert r_reopen.json()["reopen_count"] == 1

    r_val = client.post(
        f"/api/cases/{cid}/validate",
        headers={"X-User-Id": "user-ops-1"},
        json={"resolved_satisfactorily": True, "notes": "Verified 360000 INR"},
    )
    assert r_val.status_code == 200
    assert r_val.json()["status"] == "resolved"


def test_scenario2_ambiguous_requirement_and_prd_approval(client: TestClient):
    r1 = client.post(
        "/api/cases",
        headers={"X-User-Id": "user-ops-1"},
        json={"description": "We need AI to improve agent productivity."},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    cid = d1["case"]["id"]
    assert d1["case"]["status"] == "awaiting_info"
    assert len(d1["pending_questions"]) >= 2

    r2 = client.post(
        f"/api/cases/{cid}/messages",
        headers={"X-User-Id": "user-ops-1"},
        json={"content": "Post-call wrap-up notes for Tier1 agents; reduce wrap-up to <=85s with human review."},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["case"]["status"] == "awaiting_approval"
    assert len(d2["prds"]) == 1
    prd_id = d2["prds"][0]["id"]

    # Ops user cannot approve PRD
    assert client.post(f"/api/prds/{prd_id}/approve", headers={"X-User-Id": "user-ops-1"}).status_code == 403
    # PM approves PRD -> creates ticket
    r_app = client.post(f"/api/prds/{prd_id}/approve", headers={"X-User-Id": "user-pm-1"})
    assert r_app.status_code == 200
    assert r_app.json()["status"] == "approved"
    assert r_app.json()["ticket_id"].startswith("TKT-")


def test_scenario3_incorrect_initial_classification_revised(client: TestClient):
    r = client.post(
        "/api/cases",
        headers={"X-User-Id": "user-ops-1"},
        json={"description": "The system is not allowing agents to call customers after 7 PM. Please fix this."},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["case"]["classification"] == "config_or_ops"
    assert any(
        ev["previous_classification"] == "bug" and ev["new_classification"] == "config_or_ops"
        for ev in d["classification_events"]
    )
    assert len(d["pull_requests"]) == 0


def test_scenario4_conflicting_stakeholder_requirements(client: TestClient):
    r1 = client.post(
        "/api/cases",
        headers={"X-User-Id": "user-ops-1"},
        json={"description": "We need CSV collection report downloads including unmasked customer phone numbers."},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    cid = d1["case"]["id"]
    prd_id = d1["prds"][0]["id"]

    # Second stakeholder contradicts PII requirement
    r2 = client.post(
        f"/api/cases/{cid}/messages",
        headers={"X-User-Id": "user-ops-2"},
        json={
            "content": "Compliance forbids unmasked phone numbers; mask PII in all CSV exports.",
            "as_stakeholder": True,
            "stakeholder_name": "Compliance Lead",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["case"]["status"] == "conflict_blocked"
    assert d2["prds"][0]["current_version"] == 1
    assert len(d2["conflicts"]) == 1
    conf_id = d2["conflicts"][0]["id"]

    # Cannot approve PRD while conflict is open (409)
    assert client.post(f"/api/prds/{prd_id}/approve", headers={"X-User-Id": "user-pm-1"}).status_code == 409

    # PM resolves conflict -> PRD evolves to v2 without losing v1
    r_res = client.post(
        f"/api/conflicts/{conf_id}/resolve",
        headers={"X-User-Id": "user-pm-1"},
        json={"chosen_position": "B", "resolution_notes": "Mask PII by default"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["prd_version"] == 2


def test_scenario5_failed_patch_rollback_and_escalation(client: TestClient):
    r = client.post(
        "/api/cases",
        headers={"X-User-Id": "user-ops-1"},
        json={"description": "Customers are not receiving WhatsApp reminders and get duplicates during retry."},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["case"]["status"] == "escalated"
    assert len(d["pull_requests"]) == 0
    assert any(t["ticket_type"] == "bug_escalation" for t in d["tickets"])
    assert any(l["tool_name"] == "rollback_patch" for l in d["audit_logs"])


def test_dynamic_scenarios_settings_and_sandbox_simulator(client: TestClient):
    r_sc = client.get("/api/scenarios", headers={"X-User-Id": "user-ops-1"})
    assert r_sc.status_code == 200
    assert len(r_sc.json()) >= 5

    r_llm = client.post(
        "/api/settings/llm",
        headers={"X-User-Id": "user-admin-1"},
        json={"llm_provider": "simulated", "max_agent_steps": 6},
    )
    assert r_llm.status_code == 200
    assert r_llm.json()["active_mode"] == "simulated_agent"
    assert r_llm.json()["max_agent_steps"] == 6

    r_sim = client.post(
        "/api/sandbox/simulate",
        headers={"X-User-Id": "user-ops-1"},
        json={"scenario": "dashboard", "params": {"date": "2026-12-12", "region": "West"}},
    )
    assert r_sim.status_code == 200
    assert r_sim.json()["output"]["total_collected"] == 485000.0

    r_sb = client.get("/api/sandbox/status", headers={"X-User-Id": "user-ops-1"})
    assert r_sb.status_code == 200
    assert "payments" in r_sb.json()["tables"]
    assert "calling_policy.json" in r_sb.json()["configs"]
