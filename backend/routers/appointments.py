"""Appointment CRUD + 'due now' helper."""

from __future__ import annotations

import datetime as dt
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.database import cursor
from backend.routers.deps import get_user_id

router = APIRouter(prefix="/api/appointments", tags=["appointments"])


class AppointmentIn(BaseModel):
    doctor_name: str = Field(..., min_length=1, max_length=200)
    specialty: Optional[str] = Field(None, max_length=120)
    location: Optional[str] = Field(None, max_length=300)
    when_at: str = Field(..., description="ISO datetime, e.g. 2026-06-01T10:30")
    notes: Optional[str] = Field(None, max_length=500)


def _row_to_dict(row):
    return {
        "id": row["id"],
        "doctor_name": row["doctor_name"],
        "specialty": row["specialty"],
        "location": row["location"],
        "when_at": row["when_at"],
        "notes": row["notes"],
        "notified": bool(row["notified"]),
        "created_at": row["created_at"],
    }


@router.get("")
def list_appts(user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            "SELECT * FROM appointments WHERE user_id = ? ORDER BY when_at ASC",
            (user_id,),
        )
        return [_row_to_dict(r) for r in cur.fetchall()]


@router.post("")
def create_appt(body: AppointmentIn, user_id: str = Depends(get_user_id)):
    # Sanity-check the date.
    try:
        dt.datetime.fromisoformat(body.when_at)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid when_at: {exc}") from exc

    with cursor() as cur:
        cur.execute(
            """INSERT INTO appointments(user_id, doctor_name, specialty, location,
                                         when_at, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                body.doctor_name,
                body.specialty,
                body.location,
                body.when_at,
                body.notes,
            ),
        )
        cur.execute("SELECT * FROM appointments WHERE id = ?", (cur.lastrowid,))
        return _row_to_dict(cur.fetchone())


@router.put("/{appt_id}")
def update_appt(appt_id: int, body: AppointmentIn, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            """UPDATE appointments SET doctor_name=?, specialty=?, location=?,
                                        when_at=?, notes=?, notified=0
               WHERE id=? AND user_id=?""",
            (
                body.doctor_name,
                body.specialty,
                body.location,
                body.when_at,
                body.notes,
                appt_id,
                user_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
        cur.execute("SELECT * FROM appointments WHERE id = ?", (appt_id,))
        return _row_to_dict(cur.fetchone())


@router.delete("/{appt_id}")
def delete_appt(appt_id: int, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            "DELETE FROM appointments WHERE id = ? AND user_id = ?",
            (appt_id, user_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
    return {"deleted": appt_id}


@router.get("/due")
def due_now(window_minutes: int = 60, user_id: str = Depends(get_user_id)):
    """Appointments starting within the next `window_minutes`."""
    now = dt.datetime.now()
    horizon = now + dt.timedelta(minutes=window_minutes)
    with cursor() as cur:
        cur.execute(
            "SELECT * FROM appointments WHERE user_id = ? ORDER BY when_at ASC",
            (user_id,),
        )
        rows = [_row_to_dict(r) for r in cur.fetchall()]

    due = []
    for r in rows:
        try:
            when = dt.datetime.fromisoformat(r["when_at"])
        except ValueError:
            continue
        if now <= when <= horizon:
            due.append(r)
    return due
