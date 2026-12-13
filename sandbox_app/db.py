"""FinCollect Sandbox Operational Database.

Provides a deterministic, resettable SQLite database representing a live
fintech collections platform (payments, agents, call logs, WhatsApp queue).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SANDBOX_DIR = Path(__file__).resolve().parent
SANDBOX_DB_PATH = SANDBOX_DIR / "fincollect.db"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or SANDBOX_DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_sandbox_db(db_path: Path | None = None, reset: bool = False) -> Path:
    path = db_path or SANDBOX_DB_PATH
    if reset and path.exists():
        path.unlink()

    already_seeded = path.exists() and path.stat().st_size > 0
    conn = get_connection(path)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id TEXT PRIMARY KEY,
            loan_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            region TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            paid_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            team TEXT NOT NULL,
            region TEXT NOT NULL,
            calls_today INTEGER NOT NULL,
            avg_handle_sec INTEGER NOT NULL,
            wrap_up_sec INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            attempted_at_ist TEXT NOT NULL,
            status TEXT NOT NULL,
            block_reason TEXT
        );

        CREATE TABLE IF NOT EXISTS whatsapp_queue (
            id TEXT PRIMARY KEY,
            loan_id TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            template TEXT NOT NULL,
            status TEXT NOT NULL,
            retry_count INTEGER NOT NULL DEFAULT 0,
            idempotency_key TEXT NOT NULL,
            error_code TEXT,
            created_at_utc TEXT NOT NULL
        );
        """
    )

    if not already_seeded or reset:
        cur.execute("DELETE FROM payments")
        cur.execute("DELETE FROM agents")
        cur.execute("DELETE FROM call_logs")
        cur.execute("DELETE FROM whatsapp_queue")

        payments = [
            # Dec 12 IST settled payments in West (2026-12-12 04:00Z = 09:30 IST, 10:00Z = 15:30 IST)
            ("PAY-1001", "LN-801", "Aarav Mehta", "+919820112233", "West", 180000.0, "SETTLED", "2026-12-12T04:00:00Z"),
            ("PAY-1002", "LN-802", "Priya Nair", "+919820445566", "West", 180000.0, "SETTLED", "2026-12-12T10:00:00Z"),
            # Reversed payment on Dec 12 IST (should NOT count in settled total)
            ("PAY-1003", "LN-803", "Rohan Kulkarni", "+919820778899", "West", 75000.0, "REVERSED", "2026-12-12T11:30:00Z"),
            # Late UTC on Dec 12 (20:15 UTC = 2026-12-13 01:45 IST -> belongs to Dec 13 IST, NOT Dec 12 IST)
            ("PAY-1004", "LN-804", "Sneha Joshi", "+919820990011", "West", 50000.0, "SETTLED", "2026-12-12T20:15:00Z"),
            # South region settled payment
            ("PAY-1005", "LN-805", "Karthik Rao", "+919845112233", "South", 120000.0, "SETTLED", "2026-12-12T08:15:00Z"),
            # North region settled payment
            ("PAY-1006", "LN-806", "Neha Sharma", "+919811223344", "North", 95000.0, "SETTLED", "2026-12-12T06:45:00Z"),
        ]
        cur.executemany(
            "INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            payments,
        )

        agents = [
            ("AG-101", "Vikram Singh", "Collections-Tier1", "West", 42, 310, 140),
            ("AG-102", "Ananya Verma", "Collections-Tier1", "West", 39, 330, 155),
            ("AG-103", "Deepak Patel", "Collections-Tier2", "South", 34, 295, 130),
            ("AG-104", "Meera Iyer", "Collections-Tier1", "North", 45, 340, 160),
        ]
        cur.executemany(
            "INSERT INTO agents VALUES (?, ?, ?, ?, ?, ?, ?)",
            agents,
        )

        call_logs = [
            ("AG-104", "+919811223344", "2026-12-12T18:45:00+05:30", "CONNECTED", None),
            ("AG-104", "+919811223355", "2026-12-12T19:05:00+05:30", "BLOCKED", "COMPLIANCE_QUIET_HOURS"),
            ("AG-101", "+919820112233", "2026-12-12T19:14:00+05:30", "BLOCKED", "COMPLIANCE_QUIET_HOURS"),
        ]
        cur.executemany(
            "INSERT INTO call_logs (agent_id, customer_phone, attempted_at_ist, status, block_reason) VALUES (?, ?, ?, ?, ?)",
            call_logs,
        )

        wa_rows = [
            ("WA-501", "LN-801", "+919820112233", "emi_reminder_t3", "PENDING", 0, "idem-501", None, "2026-12-12T09:00:00Z"),
            ("WA-502", "LN-802", "+919820445566", "emi_reminder_t3", "PENDING", 0, "idem-502", None, "2026-12-12T09:01:00Z"),
            ("WA-503", "LN-803", "+919820778899", "emi_reminder_t3", "PENDING", 1, "idem-503", "GATEWAY_429", "2026-12-12T09:02:00Z"),
        ]
        cur.executemany(
            "INSERT INTO whatsapp_queue VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            wa_rows,
        )

    conn.commit()
    conn.close()
    return path
