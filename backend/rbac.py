"""Role-Based Access Control (RBAC) enforcement for API endpoints and AI tools."""

from __future__ import annotations

from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import User

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "ops_user": {
        "case:create",
        "case:read",
        "case:reply",
        "case:validate",
        "case:reopen",
        "followup:request",
        "knowledge:read",
        "observability:read",
        # AI agent read/investigate tools allowed on behalf of ops_user
        "tool:inspect_logs",
        "tool:query_sandbox_db",
        "tool:search_code",
        "tool:read_code",
        "tool:inspect_config",
        "tool:reproduce_endpoint",
        "tool:propose_patch",
        "tool:run_sandbox_tests",
        "tool:rollback_patch",
        "tool:create_pr",
        "tool:search_kb",
        "tool:check_duplicates",
        "tool:update_prd",
        "tool:flag_conflict",
        "tool:escalate_case",
        "tool:request_followup",
    },
    "product_manager": {
        "case:create",
        "case:read",
        "case:reply",
        "case:validate",
        "case:reopen",
        "prd:approve",
        "conflict:resolve",
        "ticket:create",
        "ticket:update",
        "followup:request",
        "feedback:submit",
        "knowledge:read",
        "knowledge:write",
        "observability:read",
        "tool:inspect_logs",
        "tool:query_sandbox_db",
        "tool:search_code",
        "tool:read_code",
        "tool:inspect_config",
        "tool:reproduce_endpoint",
        "tool:propose_patch",
        "tool:run_sandbox_tests",
        "tool:rollback_patch",
        "tool:create_pr",
        "tool:search_kb",
        "tool:check_duplicates",
        "tool:update_prd",
        "tool:flag_conflict",
        "tool:create_ticket",
        "tool:escalate_case",
        "tool:request_followup",
        "tool:record_learning",
    },
    "engineer": {
        "case:create",
        "case:read",
        "case:reply",
        "case:validate",
        "case:reopen",
        "pr:review",
        "pr:merge",
        "ticket:create",
        "ticket:update",
        "followup:request",
        "feedback:submit",
        "knowledge:read",
        "knowledge:write",
        "observability:read",
        "tool:inspect_logs",
        "tool:query_sandbox_db",
        "tool:search_code",
        "tool:read_code",
        "tool:inspect_config",
        "tool:reproduce_endpoint",
        "tool:propose_patch",
        "tool:run_sandbox_tests",
        "tool:rollback_patch",
        "tool:create_pr",
        "tool:search_kb",
        "tool:check_duplicates",
        "tool:update_prd",
        "tool:flag_conflict",
        "tool:create_ticket",
        "tool:escalate_case",
        "tool:request_followup",
        "tool:record_learning",
    },
    "admin": {"*"},
}


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def require_permission(user: User, permission: str) -> None:
    if not has_permission(user.role, permission):
        raise HTTPException(
            status_code=403,
            detail=(
                f"RBAC denied: role '{user.role}' (user '{user.name}') "
                f"lacks permission '{permission}'."
            ),
        )


def get_current_user(
    x_user_id: str | None = Header(default="user-ops-1", alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> User:
    user = db.query(User).filter(User.id == x_user_id).first()
    if not user:
        user = db.query(User).first()
    if not user:
        raise HTTPException(status_code=401, detail="No active user configured")
    return user
