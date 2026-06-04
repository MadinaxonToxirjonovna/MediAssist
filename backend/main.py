"""
FastAPI backend for MediAssist — the AI health portal.

Routes:
    GET    /                       -> SPA frontend (static)
    GET    /healthz                -> JSON health check
    GET    /docs                   -> Swagger UI
    GET    /api/model-info         -> diabetes model metadata
    POST   /api/predict            -> diabetes screening (persisted to history)
    POST   /api/diagnose           -> AI symptom / image diagnosis
    GET    /api/history            -> per-user prediction history
    DELETE /api/history/{id}
    *      /api/medications        -> CRUD + /due
    *      /api/appointments       -> CRUD + /due
    GET    /api/news               -> aggregated RSS news
    GET    /api/chat/history       -> doctor-chat history
    WS     /api/chat/ws            -> doctor chat (AI assistant)

Per-device identification: X-User-Id header (UUID stored in localStorage).
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.database import ensure_admin, init_db
from backend.model_handler import get_model
from backend.routers import admin as admin_router
from backend.routers import appointments as appointments_router
from backend.routers import auth_routes
from backend.routers import diagnose as diagnose_router
from backend.routers import history as history_router
from backend.routers import medications as medications_router
from backend.routers import news as news_router
from backend.routers import questions as questions_router
from backend.routers.deps import get_user_id
from backend.validators import validate_features

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("diabetes-api")

app = FastAPI(
    title="MediAssist — AI Health Portal",
    description=(
        "Multi-module health portal: AI symptom analysis, diabetes screening, "
        "medication & appointment reminders, doctor chat, and health news. "
        "Decision-support only — not a replacement for professional diagnosis."
    ),
    version="2.0.0",
)


@app.on_event("startup")
def _startup():
    init_db()
    ensure_admin()
    logger.info("Database initialised.")


# Register routers
app.include_router(auth_routes.router)
app.include_router(admin_router.router)
app.include_router(questions_router.router)
app.include_router(diagnose_router.router)
app.include_router(history_router.router)
app.include_router(medications_router.router)
app.include_router(appointments_router.router)
app.include_router(news_router.router)

# CORS – open for local dev; tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# ---------- Pydantic schemas ----------


class PredictRequest(BaseModel):
    pregnancies: int = Field(..., ge=0, le=20, description="Number of pregnancies")
    glucose: float = Field(..., gt=0, le=250, description="Glucose (mg/dL)")
    bloodPressure: float = Field(..., gt=0, le=130, description="Blood pressure (mm Hg)")
    skinThickness: float = Field(..., gt=0, le=80, description="Triceps skinfold (mm)")
    insulin: float = Field(..., gt=0, le=900, description="2-hour serum insulin (μU/mL)")
    bmi: float = Field(..., gt=0, le=60, description="Body mass index (kg/m²)")
    diabetesPedigreeFunction: float = Field(
        ..., gt=0, le=2.5, description="Diabetes pedigree function"
    )
    age: int = Field(..., ge=10, le=110, description="Age in years")

    def to_feature_dict(self) -> dict:
        return {
            "Pregnancies": self.pregnancies,
            "Glucose": self.glucose,
            "BloodPressure": self.bloodPressure,
            "SkinThickness": self.skinThickness,
            "Insulin": self.insulin,
            "BMI": self.bmi,
            "DiabetesPedigreeFunction": self.diabetesPedigreeFunction,
            "Age": self.age,
        }


class PredictResponse(BaseModel):
    prediction: int
    confidence: float
    risk_level: str
    probability_diabetic: float
    probability_healthy: float
    message_en: str
    message_uz: str


class ModelInfoResponse(BaseModel):
    best_model: str
    accuracy: float
    precision: float
    recall_sensitivity: float
    specificity: float
    f1: float
    roc_auc: float
    trained_on_samples: int
    feature_columns: list
    feature_importance: Optional[dict] = None


# ---------- Middleware ----------


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unhandled error during %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=500, content={"detail": "Internal server error"}
        )
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s -> %s in %.1fms",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    # Never let the browser cache the frontend assets — this is a local app and
    # it avoids the "my changes don't show up" stale-cache problem.
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css", ".webmanifest", ".svg")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# ---------- Routes ----------


PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
FAVICON_PATH = FRONTEND_DIR / "assets" / "medical-icon.svg"


@app.get("/healthz", tags=["health"])
def health():
    return {
        "status": "ok",
        "service": "diabetes-predictor",
        "docs": "/docs",
        "endpoints": ["/api/predict", "/api/model-info"],
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Serve the medical SVG as the favicon so browsers stop logging 404s."""
    if FAVICON_PATH.exists():
        return FileResponse(FAVICON_PATH, media_type="image/svg+xml")
    return Response(status_code=204)


@app.get("/api/model-info", response_model=ModelInfoResponse, tags=["model"])
def model_info():
    try:
        model = get_model()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    meta = model.metadata or {}
    selected = meta.get("selected_metrics", {})
    return ModelInfoResponse(
        best_model=meta.get("best_model", "unknown"),
        accuracy=selected.get("accuracy", 0.0),
        precision=selected.get("precision", 0.0),
        recall_sensitivity=selected.get("recall_sensitivity", 0.0),
        specificity=selected.get("specificity", 0.0),
        f1=selected.get("f1", 0.0),
        roc_auc=selected.get("roc_auc", 0.0),
        trained_on_samples=meta.get("trained_on_samples", 0),
        feature_columns=meta.get("feature_columns", []),
        feature_importance=meta.get("feature_importance"),
    )


@app.post("/api/predict", response_model=PredictResponse, tags=["predict"])
def predict(body: PredictRequest, user_id: str = Depends(get_user_id)):
    features = body.to_feature_dict()

    errors = validate_features(features)
    if errors:
        raise HTTPException(status_code=400, detail={"errors": errors})

    try:
        model = get_model()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        result = model.predict_one(features)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Prediction failed")
        raise HTTPException(status_code=500, detail="Prediction failed") from exc

    if result.prediction == 1:
        message_en = (
            "Elevated risk of diabetes detected. Please consult a physician "
            "for a confirmatory diagnosis."
        )
        message_uz = (
            "Diabet xavfi yuqori darajada aniqlandi. Iltimos, aniq tashxis "
            "uchun shifokorga murojaat qiling."
        )
    else:
        message_en = (
            "Low risk of diabetes based on the provided parameters. Maintain "
            "a healthy lifestyle and routine check-ups."
        )
        message_uz = (
            "Kiritilgan ko'rsatkichlar bo'yicha diabet xavfi past. Sog'lom "
            "turmush tarzi va muntazam tibbiy ko'rikni davom ettiring."
        )

    response = PredictResponse(
        prediction=result.prediction,
        confidence=result.confidence,
        risk_level=result.risk_level,
        probability_diabetic=result.probability_diabetic,
        probability_healthy=result.probability_healthy,
        message_en=message_en,
        message_uz=message_uz,
    )

    # Persist the prediction for the logged-in user's history view.
    try:
        from backend.database import cursor as _cursor
        from backend.database import dump_json as _dump

        with _cursor() as cur:
            cur.execute(
                "INSERT INTO predictions(user_id, kind, inputs, result) VALUES (?, ?, ?, ?)",
                (user_id, "diabetes", _dump(features), _dump(response.model_dump())),
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("History save failed: %s", exc)

    return response


# ---------- Static frontend ----------
# Serving the SPA from the same FastAPI process eliminates the need for a
# separate static server on :3000 (and the CORS dance that goes with it).
# This must be mounted LAST so API routes win path resolution.
if FRONTEND_DIR.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )
else:
    logger.warning("Frontend directory not found at %s", FRONTEND_DIR)
