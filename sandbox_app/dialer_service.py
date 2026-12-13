"""FinCollect Outbound Dialer Service."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

POLICY_PATH = Path(__file__).resolve().parent / "config" / "calling_policy.json"
IST = timezone(timedelta(hours=5, minutes=30))


def load_calling_policy() -> dict:
    with open(POLICY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def can_place_call(agent_id: str, now_ist: datetime | None = None) -> dict:
    """Evaluate whether an outbound collection call is allowed at `now_ist`."""
    policy = load_calling_policy()
    current = now_ist or datetime.now(IST)
    hour = current.hour

    start_h = int(policy["quiet_hours_start_hour"])
    end_h = int(policy["quiet_hours_end_hour"])

    in_quiet_hours = hour >= start_h or hour < end_h
    if policy.get("enforce_strict", True) and in_quiet_hours:
        return {
            "allowed": False,
            "agent_id": agent_id,
            "hour_ist": hour,
            "reason": "COMPLIANCE_QUIET_HOURS",
            "regulation": policy.get("regulation"),
            "message": (
                f"Outbound collection calls are blocked between {start_h:02d}:00 "
                f"and {end_h:02d}:00 IST ({policy.get('regulation')})."
            ),
        }

    return {
        "allowed": True,
        "agent_id": agent_id,
        "hour_ist": hour,
        "reason": "ALLOWED",
        "message": "Call permitted under active calling policy.",
    }
