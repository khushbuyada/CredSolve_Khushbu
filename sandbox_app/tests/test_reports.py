"""Tests for FinCollect Report Export Service."""

from pathlib import Path
from sandbox_app.db import init_sandbox_db
from sandbox_app.report_service import export_collection_report


def test_json_export_masks_phone_by_default(tmp_path: Path):
    db_path = tmp_path / "report.db"
    init_sandbox_db(db_path, reset=True)

    out = export_collection_report(fmt="json", db_path=db_path)
    assert out["masked_pii"] is True
    assert out["count"] == 6
    assert "****" in out["records"][0]["customer_phone"]
