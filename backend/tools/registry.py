"""Tool registry with schema definitions, RBAC enforcement, timing, and audit logging."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy.orm import Session

from backend.models import AuditLog, User
from backend.rbac import has_permission


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    permission: str
    fn: Callable[..., dict[str, Any]]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def list_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self._tools.values()
        ]

    def execute(
        self,
        name: str,
        args: dict[str, Any],
        *,
        db: Session,
        user: User,
        case_id: str | None = None,
    ) -> dict[str, Any]:
        spec = self._tools.get(name)
        if not spec:
            return {"ok": False, "error": f"Unknown tool: {name}"}

        if not has_permission(user.role, spec.permission):
            err = f"RBAC denied tool '{name}': role '{user.role}' lacks '{spec.permission}'"
            db.add(
                AuditLog(
                    case_id=case_id,
                    actor_id=user.id,
                    actor_role=user.role,
                    action="tool_denied",
                    tool_name=name,
                    input_summary=json.dumps(args, default=str)[:400],
                    output_summary=err,
                    status="denied",
                )
            )
            db.commit()
            return {"ok": False, "error": err}

        t0 = time.perf_counter()
        try:
            result = spec.fn(db=db, user=user, case_id=case_id, **args)
            status = "success" if result.get("ok", True) else "error"
        except Exception as exc:
            result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            status = "error"
        latency_ms = int((time.perf_counter() - t0) * 1000)

        db.add(
            AuditLog(
                case_id=case_id,
                actor_id=user.id,
                actor_role=user.role,
                action="tool_call",
                tool_name=name,
                input_summary=json.dumps(args, default=str)[:500],
                output_summary=json.dumps(result, default=str)[:700],
                status=status,
                latency_ms=latency_ms,
            )
        )
        db.commit()
        result["_latency_ms"] = latency_ms
        return result
