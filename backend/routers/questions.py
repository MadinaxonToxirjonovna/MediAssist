"""Q&A assistant: auto-answer common questions, escalate the rest to staff."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend import ai_client
from backend.database import cursor, dump_json, load_json
from backend.routers.deps import get_current_user, get_user_id, require_staff

router = APIRouter(prefix="/api/questions", tags=["questions"])


class AskIn(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)


class AnswerIn(BaseModel):
    answer: str = Field(..., min_length=1, max_length=4000)


def _row(r) -> dict:
    keys = r.keys() if hasattr(r, "keys") else []
    return {
        "id": r["id"],
        "question": r["question"],
        "ai_answer": load_json(r["ai_answer"]) if r["ai_answer"] else None,
        "status": r["status"],
        "doctor_answer": r["doctor_answer"],
        "answered_by": r["answered_by"],
        "topic": r["topic"] if "topic" in keys else None,
        "created_at": r["created_at"],
        "answered_at": r["answered_at"],
    }


@router.get("/faq")
def faq(user: dict = Depends(get_current_user)):
    """Common questions with ready answers (shown as quick chips)."""
    return ai_client.faq_list()


@router.post("")
def ask(body: AskIn, user_id: str = Depends(get_user_id)):
    answer, confident = ai_client.answer_question(body.question)
    status = "ai" if confident else "pending"
    # Always classify so the question is routed to a relevant doctor's queue
    # when it isn't auto-answered.
    topic = ai_client.classify_topic(body.question) if not confident else None

    with cursor() as cur:
        cur.execute(
            "INSERT INTO questions(user_id, question, ai_answer, status, topic) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, body.question, dump_json(answer) if answer else None, status, topic),
        )
        qid = cur.lastrowid
        cur.execute("SELECT * FROM questions WHERE id = ?", (qid,))
        row = _row(cur.fetchone())

    row["escalated"] = not confident
    return row


@router.get("")
def my_questions(user_id: str = Depends(get_user_id), limit: int = 50):
    limit = max(1, min(200, limit))
    with cursor() as cur:
        cur.execute(
            "SELECT * FROM questions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        return [_row(r) for r in cur.fetchall()]


# ---------- Staff (doctor / admin) ----------


@router.get("/pending")
def pending(staff: dict = Depends(require_staff), limit: int = 100):
    spec = (staff.get("specialty") or "").strip()
    with cursor() as cur:
        if staff["role"] == "admin" or not spec:
            # Admins (and doctors without a specialty set) see the whole queue.
            cur.execute(
                "SELECT * FROM questions WHERE status = 'pending' "
                "ORDER BY created_at ASC LIMIT ?",
                (limit,),
            )
        else:
            # Doctors only see questions classified for their specialty plus
            # any unclassified ones (so nothing falls through the cracks).
            cur.execute(
                "SELECT * FROM questions WHERE status = 'pending' "
                "AND (topic = ? OR topic IS NULL) "
                "ORDER BY created_at ASC LIMIT ?",
                (spec, limit),
            )
        return [_row(r) for r in cur.fetchall()]


@router.post("/{question_id}/answer")
def answer(question_id: int, body: AnswerIn, staff: dict = Depends(require_staff)):
    who = f"{staff.get('name') or staff['email']} ({staff['role']})"
    with cursor() as cur:
        cur.execute(
            "UPDATE questions SET doctor_answer = ?, answered_by = ?, status = 'doctor', "
            "answered_at = datetime('now') WHERE id = ?",
            (body.answer, who, question_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Question not found")
        cur.execute("SELECT * FROM questions WHERE id = ?", (question_id,))
        return _row(cur.fetchone())
