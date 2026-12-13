"""FinCollect WhatsApp Reminder Dispatcher.

Handles queued payment reminder delivery with gateway rate limits and retries.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from sandbox_app.db import get_connection, init_sandbox_db


class GatewayRateLimitError(RuntimeError):
    """Raised when the upstream WhatsApp BSP rejects a burst."""


MAX_BATCH_PER_DISPATCH = 2
MAX_RETRIES = 3


def default_gateway_send(phone: str, template: str, idempotency_key: str, call_index: int) -> str:
    """Simulated WhatsApp Business API gateway."""
    if call_index >= MAX_BATCH_PER_DISPATCH:
        raise GatewayRateLimitError("429 Too Many Requests: batch burst limit exceeded")
    return f"wamid.{idempotency_key}"


def dispatch_pending_reminders(
    db_path: Path | None = None,
    gateway_fn: Callable[[str, str, str, int], str] | None = None,
) -> dict:
    """Dispatch pending WhatsApp reminders.

    BUG (intentional tricky bug for Scenario 5):
    - Retries failed items without respecting batch limit or backoff, and does NOT
      record intermediate state cleanly when `retry_count == MAX_RETRIES` or rate-limited.
    - A naive fix that marks `status = 'SENT'` before calling the gateway breaks
      `test_failed_gateway_must_remain_requeueable` in `test_whatsapp.py`.
    """
    init_sandbox_db(db_path)
    sender = gateway_fn or default_gateway_send
    conn = get_connection(db_path)
    sent_ids: list[str] = []
    failed_ids: list[str] = []

    try:
        rows = conn.execute(
            "SELECT * FROM whatsapp_queue WHERE status = 'PENDING' ORDER BY created_at_utc ASC"
        ).fetchall()

        for idx, row in enumerate(rows):
            if row["retry_count"] >= MAX_RETRIES:
                conn.execute(
                    "UPDATE whatsapp_queue SET status = 'DEAD_LETTER' WHERE id = ?",
                    (row["id"],),
                )
                failed_ids.append(row["id"])
                continue

            try:
                sender(row["customer_phone"], row["template"], row["idempotency_key"], idx)
                conn.execute(
                    "UPDATE whatsapp_queue SET status = 'SENT', error_code = NULL WHERE id = ?",
                    (row["id"],),
                )
                sent_ids.append(row["id"])
            except GatewayRateLimitError:
                conn.execute(
                    "UPDATE whatsapp_queue SET retry_count = retry_count + 1, error_code = 'GATEWAY_429' WHERE id = ?",
                    (row["id"],),
                )
                failed_ids.append(row["id"])

        conn.commit()
        return {"sent": sent_ids, "failed": failed_ids}
    finally:
        conn.close()
