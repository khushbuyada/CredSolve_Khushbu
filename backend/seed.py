"""Initial seed data for RBAC users and organizational Knowledge Base."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from backend.models import KnowledgeEntry, User


def seed_initial_data(db: Session) -> None:
    users = [
        User(id="user-ops-1", name="Riya Sharma", email="riya.ops@fincollect.io", role="ops_user", team="Collections Ops"),
        User(id="user-ops-2", name="Arjun Nair", email="arjun.compliance@fincollect.io", role="ops_user", team="Compliance & Risk"),
        User(id="user-pm-1", name="Kabir Mehta", email="kabir.pm@fincollect.io", role="product_manager", team="Product Management"),
        User(id="user-eng-1", name="Sanya Kapoor", email="sanya.eng@fincollect.io", role="engineer", team="Platform Engineering"),
        User(id="user-admin-1", name="Vikram Rao", email="vikram.admin@fincollect.io", role="admin", team="Platform Admin"),
    ]
    for u in users:
        if not db.query(User).filter(User.id == u.id).first():
            db.add(u)

    kb_entries = [
        KnowledgeEntry(
            id="KB-RULE-001",
            kind="business_rule",
            title="RBI / TRAI Retail Collections Quiet Hours Policy",
            summary="Outbound collection calls are legally blocked between 19:00 and 08:00 IST.",
            content=(
                "Per POL-CALLING-2026 and RBI/TRAI Fair Practices Code, FinCollect dialer blocks outbound "
                "calls from 7:00 PM (19:00) to 8:00 AM (08:00) IST. Any exception requires Compliance Officer approval."
            ),
            tags_json=json.dumps(["compliance", "dialer", "7pm", "quiet_hours", "rbi", "trai"]),
            is_active=True,
        ),
        KnowledgeEntry(
            id="KB-DOC-002",
            kind="product_doc",
            title="FinCollect Collection Dashboard Accounting Rules",
            summary="Daily collection metrics use IST (UTC+05:30) day boundaries and exclude REVERSED payments.",
            content=(
                "Finance reconciliation defines daily collections as SUM(amount) WHERE status = 'SETTLED' "
                "within [00:00:00 IST, 23:59:59 IST]."
            ),
            tags_json=json.dumps(["dashboard", "collection", "ist", "settled", "reversed"]),
            is_active=True,
        ),
        KnowledgeEntry(
            id="KB-DOC-003",
            kind="product_doc",
            title="PII Export Governance Policy (2026)",
            summary="Customer phone numbers must be masked in exports unless explicit PM/Compliance override is approved.",
            content="feature_flags.json sets mask_pii_in_exports=true by default.",
            tags_json=json.dumps(["report", "export", "csv", "pii", "masking"]),
            conflict_note="Ops teams sometimes request unmasked exports for callbacks; requires PM conflict resolution.",
            is_active=True,
        ),
        KnowledgeEntry(
            id="KB-OLD-004",
            kind="resolved_bug",
            title="Historical Incident: WhatsApp BSP 429 Burst Limit",
            summary="Upstream WhatsApp BSP enforces MAX_BATCH_PER_DISPATCH=2 per synchronous call.",
            content="Synchronous loops exceeding 2 messages receive HTTP 429 GatewayRateLimitError.",
            tags_json=json.dumps(["whatsapp", "429", "rate_limit", "retry"]),
            is_active=True,
        ),
    ]
    for k in kb_entries:
        if not db.query(KnowledgeEntry).filter(KnowledgeEntry.id == k.id).first():
            db.add(k)

    db.commit()
