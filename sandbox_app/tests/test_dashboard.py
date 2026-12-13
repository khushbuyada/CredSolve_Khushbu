"""Tests for FinCollect Dashboard Service."""

from pathlib import Path
from sandbox_app.db import init_sandbox_db
from sandbox_app.dashboard_service import get_collection_summary


def test_settled_only_and_ist_window(tmp_path: Path):
    db_path = tmp_path / "test_fincollect.db"
    init_sandbox_db(db_path, reset=True)

    summary = get_collection_summary("2026-12-12", region="West", db_path=db_path)
    # Only PAY-1001 (180k) and PAY-1002 (180k) are SETTLED within 2026-12-12 IST.
    # PAY-1003 (75k) is REVERSED; PAY-1004 (50k) is 2026-12-12T20:15Z = 2026-12-13 01:45 IST.
    assert summary["total_collected"] == 360000.0
    assert summary["payment_count"] == 2
