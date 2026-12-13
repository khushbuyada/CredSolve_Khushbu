"""FinCollect Report Export Service."""

from __future__ import annotations

import json
from pathlib import Path

from sandbox_app.db import get_connection, init_sandbox_db

FLAGS_PATH = Path(__file__).resolve().parent / "config" / "feature_flags.json"


def _mask_phone(phone: str) -> str:
    if len(phone) <= 4:
        return "****"
    return f"{phone[:3]}****{phone[-3:]}"


def export_collection_report(
    fmt: str = "json",
    db_path: Path | None = None,
) -> dict:
    """Export collection records. Currently only supports JSON summary."""
    if fmt != "json":
        raise NotImplementedError(f"Export format '{fmt}' is not implemented yet.")

    with open(FLAGS_PATH, "r", encoding="utf-8") as f:
        flags = json.load(f)
    mask_pii = bool(flags.get("mask_pii_in_exports", True))

    init_sandbox_db(db_path)
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, loan_id, customer_name, customer_phone, region, amount, status, paid_at_utc "
            "FROM payments ORDER BY paid_at_utc ASC"
        ).fetchall()
        records = []
        for r in rows:
            item = dict(r)
            if mask_pii:
                item["customer_phone"] = _mask_phone(item["customer_phone"])
            records.append(item)
        return {"format": "json", "masked_pii": mask_pii, "count": len(records), "records": records}
    finally:
        conn.close()
