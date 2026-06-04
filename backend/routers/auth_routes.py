"""Registration / login / logout / me."""

from __future__ import annotations

import re
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend import auth
from backend.database import cursor
from backend.routers.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterIn(BaseModel):
    email: str = Field(..., max_length=200)
    password: str = Field(..., min_length=6, max_length=200)
    name: str = Field("", max_length=120)


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: str | None = Field(None, max_length=120)
    specialty: str | None = Field(None, max_length=120)
    current_password: str | None = None
    new_password: str | None = Field(None, min_length=6, max_length=200)


def _public_user(row) -> dict:
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
        "specialty": row["specialty"] if "specialty" in row.keys() else None,
    }


@router.post("/register")
def register(body: RegisterIn):
    email = body.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Invalid email address")

    pw_hash = auth.hash_password(body.password)
    try:
        with cursor() as cur:
            cur.execute(
                "INSERT INTO users(email, password_hash, name, role) VALUES (?, ?, ?, 'user')",
                (email, pw_hash, body.name.strip() or email.split("@")[0]),
            )
            user_id = cur.lastrowid
            cur.execute(
                "SELECT id, email, name, role, specialty FROM users WHERE id = ?",
                (user_id,),
            )
            row = cur.fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    token = auth.make_token(row["id"], row["email"], row["role"])
    return {"token": token, "user": _public_user(row)}


@router.post("/login")
def login(body: LoginIn):
    email = body.email.strip().lower()
    with cursor() as cur:
        cur.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = cur.fetchone()
    if not row or not auth.verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    token = auth.make_token(row["id"], row["email"], row["role"])
    return {"token": token, "user": _public_user(row)}


@router.post("/logout")
def logout():
    # Tokens are stateless; logout is handled client-side by discarding it.
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}


@router.put("/profile")
def update_profile(body: ProfileIn, user: dict = Depends(get_current_user)):
    fields = []
    params = []

    if body.name is not None:
        fields.append("name = ?")
        params.append(body.name.strip())
    if body.specialty is not None:
        fields.append("specialty = ?")
        params.append(body.specialty.strip() or None)

    # Optional password change requires the current password.
    if body.new_password:
        with cursor() as cur:
            cur.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],))
            row = cur.fetchone()
        if not row or not auth.verify_password(body.current_password or "", row["password_hash"]):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        fields.append("password_hash = ?")
        params.append(auth.hash_password(body.new_password))

    if fields:
        params.append(user["id"])
        with cursor() as cur:
            cur.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", params)

    with cursor() as cur:
        cur.execute(
            "SELECT id, email, name, role, specialty FROM users WHERE id = ?",
            (user["id"],),
        )
        return {"user": _public_user(cur.fetchone())}
