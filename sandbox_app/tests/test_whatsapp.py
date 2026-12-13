"""Tests for FinCollect WhatsApp Dispatcher."""

from pathlib import Path
from sandbox_app.db import get_connection, init_sandbox_db
from sandbox_app.whatsapp_service import GatewayRateLimitError, dispatch_pending_reminders


def test_failed_gateway_must_remain_requeueable(tmp_path: Path):
    """Any message rejected by the gateway MUST NOT be marked SENT."""
    db_path = tmp_path / "wa_requeue.db"
    init_sandbox_db(db_path, reset=True)

    def always_fail(phone, template, idem, idx):
        raise GatewayRateLimitError("429")

    res = dispatch_pending_reminders(db_path=db_path, gateway_fn=always_fail)
    assert res["sent"] == []
    assert len(res["failed"]) == 3

    conn = get_connection(db_path)
    statuses = [r["status"] for r in conn.execute("SELECT status FROM whatsapp_queue").fetchall()]
    conn.close()
    assert all(s == "PENDING" for s in statuses)


def test_zero_failure_batch_delivery_with_backoff(tmp_path: Path):
    """All 3 pending messages should eventually send without hitting gateway 429 burst."""
    db_path = tmp_path / "wa_batch.db"
    init_sandbox_db(db_path, reset=True)

    res = dispatch_pending_reminders(db_path=db_path)
    assert len(res["sent"]) == 3
    assert res["failed"] == []
