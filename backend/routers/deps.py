"""Shared auth dependencies for routers."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException

from backend import auth
from backend.database import cursor


def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    """Resolve the authenticated user from a Bearer token."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.split(" ", 1)[1].strip()
    payload = auth.verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired session")

    with cursor() as cur:
        cur.execute(
            "SELECT id, email, name, role, specialty FROM users WHERE id = ?",
            (payload.get("uid"),),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return dict(row)


def get_user_id(user: dict = Depends(get_current_user)) -> str:
    """The authenticated user's id, used as the partition key for their data."""
    return str(user["id"])


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user


def require_staff(user: dict = Depends(get_current_user)) -> dict:
    """Doctor or admin."""
    if user["role"] not in ("doctor", "admin"):
        raise HTTPException(status_code=403, detail="Doctor or admin access required")
    return user
