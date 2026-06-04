"""Medication CRUD + 'due now' helper used by the browser reminder loop."""

from __future__ import annotations

import datetime as dt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from backend.database import cursor, dump_json, load_json
from backend.routers.deps import get_user_id

router = APIRouter(prefix="/api/medications", tags=["medications"])


class MedicationIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    dose: Optional[str] = Field(None, max_length=100)
    times: List[str] = Field(..., min_length=1, max_length=10)
    days_of_week: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=500)
    active: bool = True

    @field_validator("times")
    @classmethod
    def _times(cls, v):
        for t in v:
            if not _is_hhmm(t):
                raise ValueError(f"Invalid time '{t}' (use HH:MM)")
        return v

    @field_validator("days_of_week")
    @classmethod
    def _dows(cls, v):
        if not all(0 <= d <= 6 for d in v):
            raise ValueError("days_of_week must be 0..6 (Mon=0)")
        return v


def _is_hhmm(s: str) -> bool:
    try:
        h, m = s.split(":")
        return 0 <= int(h) <= 23 and 0 <= int(m) <= 59
    except Exception:
        return False


def _row_to_dict(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "dose": row["dose"],
        "times": load_json(row["times"], default=[]),
        "days_of_week": load_json(row["days_of_week"], default=[0, 1, 2, 3, 4, 5, 6]),
        "start_date": row["start_date"],
        "end_date": row["end_date"],
        "notes": row["notes"],
        "active": bool(row["active"]),
        "created_at": row["created_at"],
    }


@router.get("")
def list_meds(user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            "SELECT * FROM medications WHERE user_id = ? ORDER BY active DESC, created_at DESC",
            (user_id,),
        )
        return [_row_to_dict(r) for r in cur.fetchall()]


@router.post("")
def create_med(body: MedicationIn, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            """INSERT INTO medications(user_id, name, dose, times, days_of_week,
                                       start_date, end_date, notes, active)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                body.name,
                body.dose,
                dump_json(body.times),
                dump_json(body.days_of_week),
                body.start_date,
                body.end_date,
                body.notes,
                int(body.active),
            ),
        )
        cur.execute("SELECT * FROM medications WHERE id = ?", (cur.lastrowid,))
        return _row_to_dict(cur.fetchone())


@router.put("/{med_id}")
def update_med(med_id: int, body: MedicationIn, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            """UPDATE medications SET name=?, dose=?, times=?, days_of_week=?,
                                       start_date=?, end_date=?, notes=?, active=?
               WHERE id=? AND user_id=?""",
            (
                body.name,
                body.dose,
                dump_json(body.times),
                dump_json(body.days_of_week),
                body.start_date,
                body.end_date,
                body.notes,
                int(body.active),
                med_id,
                user_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
        cur.execute("SELECT * FROM medications WHERE id = ?", (med_id,))
        return _row_to_dict(cur.fetchone())


@router.delete("/{med_id}")
def delete_med(med_id: int, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            "DELETE FROM medications WHERE id = ? AND user_id = ?",
            (med_id, user_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
    return {"deleted": med_id}


@router.get("/due")
def due_now(window_minutes: int = 5, user_id: str = Depends(get_user_id)):
    """Return medications whose scheduled time falls in [now-1min, now+window].

    The frontend polls this every minute. The small lookback catches the case
    where the user opens the page a few seconds after the scheduled minute,
    so they don't miss the alarm. Frontend dedupes by (id, fire_at).
    """
    now = dt.datetime.now()
    dow = now.weekday()  # Mon=0
    lookback = now - dt.timedelta(minutes=1)
    horizon = now + dt.timedelta(minutes=window_minutes)
    meds = list_meds(user_id=user_id)
    due = []
    for m in meds:
        if not m["active"]:
            continue
        if dow not in m["days_of_week"]:
            continue
        for t in m["times"]:
            h, mm = (int(x) for x in t.split(":"))
            slot = now.replace(hour=h, minute=mm, second=0, microsecond=0)
            if lookback <= slot <= horizon:
                due.append({**m, "fire_at": slot.isoformat(timespec="minutes"), "time": t})
                break
    return due
