# Mandatory Scenarios Walkthrough Guide

Start the server (`uvicorn backend.main:app --port 8000`) and open `http://127.0.0.1:8000`.
Use the **RBAC Persona Switcher** in the top-right and the **Mandatory Demos** bar at the top.

---

### Scenario 1: Ambiguous Bug (`The collection dashboard is showing incorrect numbers.`)
1. Stay as **Riya Sharma (`ops_user`)** and click **`+ S1: Ambiguous Bug (Dashboard)`**.
2. Observe the AI inspects `app.log`, `payments` DB, and `dashboard_service.py`, identifies the ₹4,85,000 vs ₹3,60,000 discrepancy, and asks targeted clarifying questions (`awaiting_info`).
3. Reply: `West region for 2026-12-12. Exclude REVERSED payments and use IST boundaries.`
4. The AI patches `data/sandboxes/<case_id>/sandbox_app/dashboard_service.py`, runs `pytest` (passes), and creates a Pull Request (`pr_ready`).
5. Go to **PRs & Tickets**: try clicking **Approve & Merge** as `ops_user` -> observe **RBAC 403 denial**. Switch to **Sanya Kapoor (`engineer`)** and click **Approve & Merge**.
6. Back in **Cases & Agent**, test **Reopen** (increments `reopen_count`) and **Validate Resolved**.

### Scenario 2: Ambiguous Requirement (`We need AI to improve agent productivity.`)
1. Click **`+ S2: Ambiguous Req (AI Productivity)`**.
2. Observe the AI queries `agents` telemetry (~46% of handle time is `wrap_up_sec`), challenges the vague "add AI" assumption, and asks 3 sharp questions.
3. Reply: `Focus on post-call wrap-up notes for Tier1 agents; target <= 85s wrap-up with mandatory agent review.`
4. View the generated structured PRD in **PRDs & Conflicts** (alternatives, acceptance criteria, metrics, edge cases). Switch to **Kabir Mehta (`product_manager`)** and click **Approve PRD & Create Tickets**.

### Scenario 3: Incorrect Initial Classification (`Agents blocked from calling after 7 PM`)
1. Click **`+ S3: Wrong Initial Class (7 PM Dialer)`**.
2. Inspect the right-hand **Classification & Revisions** panel: initial hypothesis `bug` is revised to `config_or_ops` citing `POL-CALLING-2026` (`calling_policy.json`) and RBI/TRAI quiet hours. Zero code patches are made.

### Scenario 4: Conflicting Information (Contradictory Stakeholder Requirements)
1. Click **`+ S4: Feature Req (CSV Export -> Conflict)`** -> creates PRD v1 with unmasked phone numbers for Ops.
2. Check **"Reply as Second Stakeholder"** (`Compliance Lead (Arjun)`) and send: `Compliance forbids raw phone numbers; mask PII in all CSV exports.`
3. Observe `status = conflict_blocked`, PRD stays at v1 (no silent overwrite!), and **PRDs & Conflicts** shows Position A vs Position B side-by-side. Switch to `product_manager` to resolve -> creates PRD v2 preserving v1.

### Scenario 5: Failed Autonomous Resolution (WhatsApp 429 Bug)
1. Click **`+ S5: Failed Auto-Fix (WhatsApp 429)`**.
2. Inspect the right-hand **Audit Trail**: AI calls `propose_patch`, runs `run_sandbox_tests` (`test_whatsapp.py` **FAILS**), calls `rollback_patch`, and calls `escalate_case` creating a P1 escalation ticket with the full traceback and architectural recommendation.
