"""FinCollect Collection Dashboard Service.

Provides daily collection totals by IST calendar date and optional region.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sandbox_app.db import get_connection, init_sandbox_db

IST = timezone(timedelta(hours=5, minutes=30))


def get_collection_summary(
    date_str: str,
    region: str | None = None,
    db_path: Path | None = None,
) -> dict:
    """Return collection summary for a given YYYY-MM-DD date.

    BUG (intentional for Scenario 1 investigation):
    1. Filters by UTC prefix `paid_at_utc LIKE '<date_str>%'` instead of converting
       the IST calendar day [00:00 IST, 23:59:59 IST] to UTC bounds.
    2. Includes REVERSED payments in `total_collected` instead of filtering `status = 'SETTLED'`.
    """
    init_sandbox_db(db_path)
    conn = get_connection(db_path)
    try:
        query = (
            "SELECT id, amount, status, region, paid_at_utc "
            "FROM payments WHERE paid_at_utc LIKE ?"
        )
        params: list = [f"{date_str}%"]
        if region:
            query += " AND region = ?"
            params.append(region)

        rows = conn.execute(query, params).fetchall()
        total_collected = sum(float(r["amount"]) for r in rows)
        return {
            "date": date_str,
            "region": region or "ALL",
            "total_collected": total_collected,
            "payment_count": len(rows),
            "currency": "INR",
        }
    finally:
        conn.close()
