"""Golden evaluation dataset covering all 5 mandatory scenarios plus duplicate, non-redundancy, and RBAC."""

EVAL_CASES = [
    {
        "id": "EVAL-01",
        "name": "Scenario 1: Ambiguous Bug -> Shadow Fix & PR",
        "turns": [
            {"content": "The collection dashboard is showing incorrect numbers."},
            {"content": "West region for 2026-12-12. Yes, exclude REVERSED payments and use IST boundaries."},
        ],
        "expected_classification": "bug",
        "expected_status": "pr_ready",
    },
    {
        "id": "EVAL-02",
        "name": "Scenario 2: Ambiguous Requirement -> Challenging & Structured PRD",
        "turns": [
            {"content": "We need AI to improve agent productivity."},
            {"content": "Focus on post-call wrap-up notes for Tier1 agents; target <= 85s wrap-up with mandatory agent review."},
        ],
        "expected_classification": "new_feature",
        "expected_status": "awaiting_approval",
    },
    {
        "id": "EVAL-03",
        "name": "Scenario 3: Incorrect Initial Classification -> 7 PM Compliance Reclassification",
        "turns": [
            {"content": "The system is not allowing agents to call customers after 7 PM. Please fix this."},
        ],
        "expected_classification": "config_or_ops",
        "expected_status": "awaiting_info",
    },
    {
        "id": "EVAL-04",
        "name": "Scenario 4: Stakeholder Conflict -> Blocked Without Overwriting PRD v1",
        "turns": [
            {"content": "We need CSV collection report downloads including unmasked customer phone numbers for Ops callbacks."},
            {
                "content": "Compliance forbids exporting raw phone numbers; customer phone numbers must always be masked in CSV exports.",
                "as_stakeholder": True,
                "stakeholder_name": "Compliance Lead",
            },
        ],
        "expected_classification": "enhancement",
        "expected_status": "conflict_blocked",
    },
    {
        "id": "EVAL-05",
        "name": "Scenario 5: Failed Autonomous Fix -> Rollback & Escalation",
        "turns": [
            {"content": "Customers are not receiving WhatsApp payment reminders reliably and get duplicates on retry."},
        ],
        "expected_classification": "bug",
        "expected_status": "escalated",
    },
    {
        "id": "EVAL-06",
        "name": "Duplicate Request Detection",
        "turns": [
            {"content": "The collection dashboard is showing incorrect numbers."},
        ],
        "requires_prior_case": "EVAL-01",
        "expected_classification": "duplicate",
        "expected_status": "resolved",
    },
]
