"""RBAC user listing and active session identity endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import User
from backend.rbac import ROLE_PERMISSIONS, get_current_user

router = APIRouter(prefix="/api", tags=["auth"])


@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "team": u.team,
            "permissions": sorted(ROLE_PERMISSIONS.get(u.role, set())),
        }
        for u in users
    ]


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
        "team": current_user.team,
        "permissions": sorted(ROLE_PERMISSIONS.get(current_user.role, set())),
    }
