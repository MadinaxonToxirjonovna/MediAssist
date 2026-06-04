"""General-purpose diagnosis endpoint.

Accepts free-text symptoms + optional image, runs them through the AI client,
saves the result to the predictions history table.
"""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from backend import ai_client
from backend.database import cursor, dump_json
from backend.routers.deps import get_user_id

router = APIRouter(prefix="/api/diagnose", tags=["diagnose"])

ALLOWED_IMAGE_MIME = {"image/png", "image/jpeg", "image/webp", "image/gif"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB


@router.post("")
async def diagnose(
    symptoms: str = Form(..., min_length=3, max_length=4000),
    image: Optional[UploadFile] = File(None),
    user_id: str = Depends(get_user_id),
):
    image_bytes = None
    mime = None
    if image is not None:
        mime = image.content_type or ""
        if mime not in ALLOWED_IMAGE_MIME:
            raise HTTPException(status_code=400, detail=f"Unsupported image type: {mime}")
        image_bytes = await image.read()
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=400, detail="Image is too large (max 8 MB)")

    result = ai_client.diagnose(symptoms, image_bytes=image_bytes, mime=mime)

    payload = {
        "summary_en": result.summary_en,
        "summary_uz": result.summary_uz,
        "likely_conditions": result.likely_conditions,
        "advice_en": result.advice_en,
        "advice_uz": result.advice_uz,
        "urgency": result.urgency,
        "used_model": result.used_model,
    }

    with cursor() as cur:
        cur.execute(
            "INSERT INTO predictions(user_id, kind, inputs, result) VALUES (?, ?, ?, ?)",
            (
                user_id,
                "image" if image_bytes else "general",
                dump_json({"symptoms": symptoms, "has_image": bool(image_bytes)}),
                dump_json(payload),
            ),
        )
        prediction_id = cur.lastrowid

    return {"id": prediction_id, **payload}
