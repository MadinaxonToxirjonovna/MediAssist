"""Read-only history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.database import cursor, load_json, row_to_dict
from backend.routers.deps import get_user_id

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
def list_history(user_id: str = Depends(get_user_id), limit: int = 100):
    limit = max(1, min(500, limit))
    with cursor() as cur:
        cur.execute(
            "SELECT id, created_at, kind, inputs, result FROM predictions "
            "WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        rows = cur.fetchall()

    return [
        {
            "id": r["id"],
            "created_at": r["created_at"],
            "kind": r["kind"],
            "inputs": load_json(r["inputs"], default={}),
            "result": load_json(r["result"], default={}),
        }
        for r in rows
    ]


@router.delete("/{prediction_id}")
def delete_prediction(prediction_id: int, user_id: str = Depends(get_user_id)):
    with cursor() as cur:
        cur.execute(
            "DELETE FROM predictions WHERE id = ? AND user_id = ?",
            (prediction_id, user_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
    return {"deleted": prediction_id}
