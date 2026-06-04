"""Admin-only endpoints: list users, change roles."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.database import cursor
from backend.routers.deps import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])

VALID_ROLES = {"user", "doctor", "admin"}


class RoleIn(BaseModel):
    role: str


@router.get("/users")
def list_users(admin: dict = Depends(require_admin)):
    with cursor() as cur:
        cur.execute(
            "SELECT id, email, name, role, created_at FROM users ORDER BY created_at DESC"
        )
        return [dict(r) for r in cur.fetchall()]


@router.post("/users/{user_id}/role")
def set_role(user_id: int, body: RoleIn, admin: dict = Depends(require_admin)):
    role = body.role.strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Role must be one of {sorted(VALID_ROLES)}")

    # Prevent an admin from demoting themselves into a lockout if they are the last admin.
    if user_id == admin["id"] and role != "admin":
        with cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'")
            if cur.fetchone()["n"] <= 1:
                raise HTTPException(status_code=400, detail="Cannot demote the last admin")

    with cursor() as cur:
        cur.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="User not found")
        cur.execute("SELECT id, email, name, role FROM users WHERE id = ?", (user_id,))
        return dict(cur.fetchone())


@router.get("/stats")
def stats(admin: dict = Depends(require_admin)):
    with cursor() as cur:
        cur.execute("SELECT role, COUNT(*) AS n FROM users GROUP BY role")
        roles = {r["role"]: r["n"] for r in cur.fetchall()}
        cur.execute("SELECT COUNT(*) AS n FROM questions WHERE status = 'pending'")
        pending = cur.fetchone()["n"]
    return {"roles": roles, "pending_questions": pending}
