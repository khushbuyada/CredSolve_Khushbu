"""Tests for FinCollect Dialer Compliance Service."""

from datetime import datetime, timedelta, timezone
from sandbox_app.dialer_service import can_place_call

IST = timezone(timedelta(hours=5, minutes=30))


def test_daytime_call_allowed():
    dt = datetime(2026, 12, 12, 14, 30, tzinfo=IST)
    res = can_place_call("AG-101", now_ist=dt)
    assert res["allowed"] is True


def test_quiet_hours_call_blocked():
    dt = datetime(2026, 12, 12, 19, 15, tzinfo=IST)
    res = can_place_call("AG-101", now_ist=dt)
    assert res["allowed"] is False
    assert res["reason"] == "COMPLIANCE_QUIET_HOURS"
