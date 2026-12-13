"""Authorised FinCollect sandbox investigation, reproduction, patching, and test tools."""

from __future__ import annotations

import difflib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.config import settings
from backend.models import PullRequest
from backend.tools.registry import ToolRegistry, ToolSpec

IST = timezone(timedelta(hours=5, minutes=30))


def _ensure_shadow_sandbox(case_id: str) -> Path:
    """Create an isolated shadow copy of sandbox_app for safe patching & testing."""
    target_root = settings.shadow_sandboxes_dir / case_id
    shadow_app = target_root / "sandbox_app"
    if not shadow_app.exists():
        target_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            settings.sandbox_dir,
            shadow_app,
            ignore=shutil.ignore_patterns("__pycache__", "*.db", ".pytest_cache"),
        )
    return target_root


def _safe_rel_path(base: Path, rel_path: str) -> Path:
    candidate = (base / rel_path).resolve()
    if not str(candidate).startswith(str(base.resolve())):
        raise ValueError(f"Path traversal blocked: {rel_path}")
    return candidate


def tool_inspect_logs(pattern: str = "", limit: int = 30, **_: Any) -> dict[str, Any]:
    log_path = settings.sandbox_dir / "logs" / "app.log"
    if not log_path.exists():
        return {"ok": False, "error": "app.log not found"}
    lines = log_path.read_text(encoding="utf-8").splitlines()
    if pattern:
        pat = pattern.lower()
        lines = [ln for ln in lines if pat in ln.lower()]
    return {"ok": True, "count": len(lines[-limit:]), "lines": lines[-limit:]}


def tool_query_sandbox_db(sql: str, **_: Any) -> dict[str, Any]:
    cleaned = sql.strip().rstrip(";")
    upper = cleaned.upper()
    if not upper.startswith("SELECT"):
        return {"ok": False, "error": "Safety block: only read-only SELECT queries are permitted."}
    forbidden = ("DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "ATTACH ", "PRAGMA ")
    if any(tok in upper for tok in forbidden):
        return {"ok": False, "error": "Safety block: mutating SQL keywords are forbidden."}

    from sandbox_app.db import init_sandbox_db

    db_path = init_sandbox_db()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(cleaned).fetchall()[:50]]
        return {"ok": True, "row_count": len(rows), "rows": rows}
    finally:
        conn.close()


def tool_search_code(query: str, **_: Any) -> dict[str, Any]:
    q = query.lower()
    matches: list[dict[str, Any]] = []
    for path in settings.sandbox_dir.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".json"} and "__pycache__" not in path.parts:
            rel = path.relative_to(settings.sandbox_dir).as_posix()
            for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if q in line.lower():
                    matches.append({"file": rel, "line": idx, "text": line.strip()[:160]})
                    if len(matches) >= 30:
                        return {"ok": True, "matches": matches}
    return {"ok": True, "matches": matches}


def tool_read_code(rel_path: str, start_line: int = 1, end_line: int = 120, **_: Any) -> dict[str, Any]:
    target = _safe_rel_path(settings.sandbox_dir, rel_path)
    if not target.exists():
        return {"ok": False, "error": f"File not found: {rel_path}"}
    lines = target.read_text(encoding="utf-8").splitlines()
    start = max(1, start_line)
    end = min(len(lines), end_line)
    numbered = [f"{i}: {lines[i - 1]}" for i in range(start, end + 1)]
    return {"ok": True, "file": rel_path, "total_lines": len(lines), "content": "\n".join(numbered)}


def tool_inspect_config(config_name: str = "all", **_: Any) -> dict[str, Any]:
    cfg_dir = settings.sandbox_dir / "config"
    configs = {}
    for p in cfg_dir.glob("*.json"):
        if config_name in ("all", p.name, p.stem):
            configs[p.name] = json.loads(p.read_text(encoding="utf-8"))
    if not configs:
        return {"ok": False, "error": f"Config '{config_name}' not found"}
    return {"ok": True, "configs": configs}


def tool_reproduce_endpoint(scenario: str, params: dict[str, Any] | None = None, **_: Any) -> dict[str, Any]:
    params = params or {}
    from sandbox_app.db import init_sandbox_db

    tmp_db = settings.shadow_sandboxes_dir / "_repro_tmp.db"
    init_sandbox_db(tmp_db, reset=True)

    if scenario == "dashboard":
        from sandbox_app.dashboard_service import get_collection_summary

        res = get_collection_summary(
            date_str=params.get("date", "2026-12-12"),
            region=params.get("region", "West"),
            db_path=tmp_db,
        )
        return {"ok": True, "scenario": "dashboard", "output": res}

    if scenario == "dialer":
        from sandbox_app.dialer_service import can_place_call

        hour = int(params.get("hour_ist", 19))
        dt = datetime(2026, 12, 12, hour, 15, tzinfo=IST)
        res = can_place_call(agent_id=params.get("agent_id", "AG-104"), now_ist=dt)
        return {"ok": True, "scenario": "dialer", "output": res}

    if scenario == "whatsapp":
        from sandbox_app.whatsapp_service import dispatch_pending_reminders

        res = dispatch_pending_reminders(db_path=tmp_db)
        return {"ok": True, "scenario": "whatsapp", "output": res}

    if scenario == "reports":
        from sandbox_app.report_service import export_collection_report

        try:
            res = export_collection_report(fmt=params.get("fmt", "csv"), db_path=tmp_db)
            return {"ok": True, "scenario": "reports", "output": res}
        except Exception as exc:
            return {"ok": True, "scenario": "reports", "raised": f"{type(exc).__name__}: {exc}"}

    return {"ok": False, "error": f"Unknown reproduction scenario: {scenario}"}


def tool_propose_patch(
    case_id: str | None,
    rel_path: str,
    target_snippet: str,
    replacement_snippet: str,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required for shadow sandbox patching"}
    shadow_root = _ensure_shadow_sandbox(case_id)
    shadow_app = shadow_root / "sandbox_app"
    target_file = _safe_rel_path(shadow_app, rel_path)
    if not target_file.exists():
        return {"ok": False, "error": f"File not found in shadow sandbox: {rel_path}"}

    original_text = target_file.read_text(encoding="utf-8")
    if target_snippet not in original_text:
        return {"ok": False, "error": f"Target snippet not found in {rel_path}"}

    new_text = original_text.replace(target_snippet, replacement_snippet, 1)
    target_file.write_text(new_text, encoding="utf-8")

    diff = "\n".join(
        difflib.unified_diff(
            original_text.splitlines(),
            new_text.splitlines(),
            fromfile=f"a/sandbox_app/{rel_path}",
            tofile=f"b/sandbox_app/{rel_path}",
            lineterm="",
        )
    )
    return {"ok": True, "file": rel_path, "diff_text": diff}


def tool_rollback_patch(case_id: str | None, rel_path: str, **_: Any) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    shadow_root = _ensure_shadow_sandbox(case_id)
    prod_file = _safe_rel_path(settings.sandbox_dir, rel_path)
    shadow_file = _safe_rel_path(shadow_root / "sandbox_app", rel_path)
    if not prod_file.exists():
        return {"ok": False, "error": f"Original file not found: {rel_path}"}
    shutil.copy2(prod_file, shadow_file)
    return {"ok": True, "rolled_back": rel_path}


def tool_run_sandbox_tests(case_id: str | None, test_file: str = "", **_: Any) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    shadow_root = _ensure_shadow_sandbox(case_id)
    test_target = f"sandbox_app/tests/{test_file}" if test_file else "sandbox_app/tests"
    cmd = [sys.executable, "-m", "pytest", test_target, "-v", "--tb=short"]

    env = os.environ.copy()
    env["PYTHONPATH"] = str(shadow_root)

    proc = subprocess.run(
        cmd,
        cwd=str(shadow_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=settings.tool_timeout_sec,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return {
        "ok": True,
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "passed": proc.returncode == 0,
        "output": output[-3000:],
    }


def tool_create_pr(
    db: Any,
    case_id: str | None,
    branch_name: str,
    target_file: str,
    summary: str,
    diff_text: str,
    test_command: str,
    test_passed: bool,
    test_output: str,
    **_: Any,
) -> dict[str, Any]:
    if not case_id:
        return {"ok": False, "error": "case_id required"}
    if not test_passed:
        return {"ok": False, "error": "Policy guard: cannot open PR when tests are failing."}

    pr_id = f"PR-{case_id}-{db.query(PullRequest).filter(PullRequest.case_id == case_id).count() + 1}"
    pr = PullRequest(
        id=pr_id,
        case_id=case_id,
        branch_name=branch_name,
        target_file=target_file,
        summary=summary,
        diff_text=diff_text,
        test_command=test_command,
        test_passed=test_passed,
        test_output=test_output,
        status="pending_review",
    )
    db.add(pr)
    db.commit()
    return {"ok": True, "pr_id": pr_id, "status": pr.status, "branch": branch_name}


def register_sandbox_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="inspect_logs",
            description="Search FinCollect application logs for errors, warnings, or service events.",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Substring filter"},
                    "limit": {"type": "integer", "default": 30},
                },
            },
            permission="tool:inspect_logs",
            fn=tool_inspect_logs,
        )
    )
    registry.register(
        ToolSpec(
            name="query_sandbox_db",
            description="Run a read-only SELECT SQL query on the FinCollect operational SQLite DB (tables: payments, agents, call_logs, whatsapp_queue).",
            parameters={
                "type": "object",
                "properties": {"sql": {"type": "string"}},
                "required": ["sql"],
            },
            permission="tool:query_sandbox_db",
            fn=tool_query_sandbox_db,
        )
    )
    registry.register(
        ToolSpec(
            name="search_code",
            description="Search FinCollect source and config files for a keyword or symbol.",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            permission="tool:search_code",
            fn=tool_search_code,
        )
    )
    registry.register(
        ToolSpec(
            name="read_code",
            description="Read lines from a FinCollect source or config file.",
            parameters={
                "type": "object",
                "properties": {
                    "rel_path": {"type": "string"},
                    "start_line": {"type": "integer", "default": 1},
                    "end_line": {"type": "integer", "default": 120},
                },
                "required": ["rel_path"],
            },
            permission="tool:read_code",
            fn=tool_read_code,
        )
    )
    registry.register(
        ToolSpec(
            name="inspect_config",
            description="Read FinCollect compliance policies and feature flags.",
            parameters={
                "type": "object",
                "properties": {"config_name": {"type": "string", "default": "all"}},
            },
            permission="tool:inspect_config",
            fn=tool_inspect_config,
        )
    )
    registry.register(
        ToolSpec(
            name="reproduce_endpoint",
            description="Safely reproduce behavior of a FinCollect service ('dashboard', 'dialer', 'whatsapp', 'reports').",
            parameters={
                "type": "object",
                "properties": {
                    "scenario": {"type": "string", "enum": ["dashboard", "dialer", "whatsapp", "reports"]},
                    "params": {"type": "object"},
                },
                "required": ["scenario"],
            },
            permission="tool:reproduce_endpoint",
            fn=tool_reproduce_endpoint,
        )
    )
    registry.register(
        ToolSpec(
            name="propose_patch",
            description="Apply a candidate code patch in an isolated shadow sandbox for testing (never touches production).",
            parameters={
                "type": "object",
                "properties": {
                    "rel_path": {"type": "string"},
                    "target_snippet": {"type": "string"},
                    "replacement_snippet": {"type": "string"},
                },
                "required": ["rel_path", "target_snippet", "replacement_snippet"],
            },
            permission="tool:propose_patch",
            fn=tool_propose_patch,
        )
    )
    registry.register(
        ToolSpec(
            name="rollback_patch",
            description="Revert a shadow sandbox file back to baseline after failed tests.",
            parameters={
                "type": "object",
                "properties": {"rel_path": {"type": "string"}},
                "required": ["rel_path"],
            },
            permission="tool:rollback_patch",
            fn=tool_rollback_patch,
        )
    )
    registry.register(
        ToolSpec(
            name="run_sandbox_tests",
            description="Execute pytest in the isolated shadow sandbox to validate a fix.",
            parameters={
                "type": "object",
                "properties": {"test_file": {"type": "string", "default": ""}},
            },
            permission="tool:run_sandbox_tests",
            fn=tool_run_sandbox_tests,
        )
    )
    registry.register(
        ToolSpec(
            name="create_pr",
            description="Create a Pull Request for human engineer review after sandbox tests pass.",
            parameters={
                "type": "object",
                "properties": {
                    "branch_name": {"type": "string"},
                    "target_file": {"type": "string"},
                    "summary": {"type": "string"},
                    "diff_text": {"type": "string"},
                    "test_command": {"type": "string"},
                    "test_passed": {"type": "boolean"},
                    "test_output": {"type": "string"},
                },
                "required": ["branch_name", "target_file", "summary", "diff_text", "test_command", "test_passed", "test_output"],
            },
            permission="tool:create_pr",
            fn=tool_create_pr,
        )
    )
