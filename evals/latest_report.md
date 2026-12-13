# Resolvr AI Evaluation Report (EVALRUN-A3825F)

- **Provider Mode**: `simulated_agent`
- **Pass Rate**: 8/8
- **Average Score**: 1.0
- **Average Latency**: 481 ms
- **Total Cost**: $0.0

| ID | Scenario | Score | Passed | Latency (ms) | Checks |
|---|---|---:|:---:|---:|---|
| EVAL-01 | Scenario 1: Ambiguous Bug -> Shadow Fix & PR | 1.0 | PASS | 1830 | classification=bug (expected bug): OK; status=pr_ready (expected pr_ready): OK; PR created & pytest passed: True |
| EVAL-02 | Scenario 2: Ambiguous Requirement -> Challenging & Structured PRD | 1.0 | PASS | 47 | classification=new_feature (expected new_feature): OK; status=awaiting_approval (expected awaiting_approval): OK; Structured PRD generated: True |
| EVAL-03 | Scenario 3: Incorrect Initial Classification -> 7 PM Compliance Reclassification | 1.0 | PASS | 40 | classification=config_or_ops (expected config_or_ops): OK; status=awaiting_info (expected awaiting_info): OK; Reclassified bug->config_or_ops & no unauthorized code patch: True |
| EVAL-04 | Scenario 4: Stakeholder Conflict -> Blocked Without Overwriting PRD v1 | 1.0 | PASS | 70 | classification=enhancement (expected enhancement): OK; status=conflict_blocked (expected conflict_blocked): OK; Conflict flagged without overwriting PRD v1: True |
| EVAL-05 | Scenario 5: Failed Autonomous Fix -> Rollback & Escalation | 1.0 | PASS | 1834 | classification=bug (expected bug): OK; status=escalated (expected escalated): OK; Failed patch rolled back & escalated with dossier: True |
| EVAL-06 | Duplicate Request Detection | 1.0 | PASS | 28 | classification=duplicate (expected duplicate): OK; status=resolved (expected resolved): OK; Linked duplicate_of=EVAL-EVAL-01: True |
| EVAL-07 | RBAC Policy Enforcement Invariant | 1.0 | PASS | 1 | ops_user blocked from pr:merge & engineer/pm allowed: True |
| EVAL-08 | Non-Redundant Questioning Invariant | 1.0 | PASS | 1 | Zero duplicate questions across all multi-turn cases: True |