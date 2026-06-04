"""Basic API tests for the FastAPI backend.

Run from the project root:
    pytest tests/

The model must be trained first (`python ml_model/train_model.py`) so that
the prediction endpoint can load the .pkl artifacts.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.main import app  # noqa: E402

client = TestClient(app)

# Trigger startup (init_db + ensure_admin) for the test client.
with client:
    pass


VALID_PAYLOAD = {
    "pregnancies": 2,
    "glucose": 130,
    "bloodPressure": 78,
    "skinThickness": 25,
    "insulin": 90,
    "bmi": 31.5,
    "diabetesPedigreeFunction": 0.45,
    "age": 35,
}


def _auth_header() -> dict:
    """Register a fresh user and return an Authorization header."""
    email = f"test_{uuid.uuid4().hex[:10]}@example.com"
    res = client.post(
        "/api/auth/register",
        json={"email": email, "password": "secret123", "name": "Tester"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _model_trained() -> bool:
    return (
        (PROJECT_ROOT / "ml_model" / "diabetes_model.pkl").exists()
        and (PROJECT_ROOT / "ml_model" / "scaler.pkl").exists()
    )


needs_model = pytest.mark.skipif(
    not _model_trained(), reason="Model artifacts missing; run train_model.py first."
)


# ---------- public ----------


def test_health():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_root_serves_frontend():
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")


def test_predict_requires_auth():
    res = client.post("/api/predict", json=VALID_PAYLOAD)
    assert res.status_code == 401


# ---------- auth ----------


def test_register_and_login():
    email = f"u_{uuid.uuid4().hex[:10]}@example.com"
    r1 = client.post("/api/auth/register", json={"email": email, "password": "secret123"})
    assert r1.status_code == 200
    assert r1.json()["user"]["role"] == "user"

    r2 = client.post("/api/auth/login", json={"email": email, "password": "secret123"})
    assert r2.status_code == 200
    assert "token" in r2.json()

    r3 = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert r3.status_code == 401


# ---------- model / predict ----------


@needs_model
def test_model_info_endpoint():
    res = client.get("/api/model-info")
    assert res.status_code == 200
    body = res.json()
    assert "best_model" in body
    assert 0.0 <= body["accuracy"] <= 1.0
    assert len(body["feature_columns"]) == 8


@needs_model
def test_predict_valid_payload():
    res = client.post("/api/predict", json=VALID_PAYLOAD, headers=_auth_header())
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["prediction"] in (0, 1)
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["risk_level"] in {"low", "moderate", "high", "very_high"}


@pytest.mark.parametrize("field", ["glucose", "bloodPressure", "skinThickness", "insulin", "bmi"])
def test_predict_rejects_zero_in_critical_fields(field):
    payload = {**VALID_PAYLOAD, field: 0}
    res = client.post("/api/predict", json=payload, headers=_auth_header())
    assert res.status_code in (400, 422)


# ---------- questions / escalation ----------


def test_question_autoanswer_or_escalate():
    headers = _auth_header()
    # A FAQ-style question should auto-answer in mock mode.
    r = client.post("/api/questions", json={"question": "diabet belgilari qanday?"}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("ai", "pending")

    # An obscure question should escalate (mock mode has no FAQ match).
    r2 = client.post(
        "/api/questions",
        json={"question": "zxqwv unknown gibberish topic 9981"},
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["status"] == "pending"


def test_admin_seeded_and_can_list_users():
    # The prototype admin is seeded on startup.
    r = client.post("/api/auth/login", json={"email": "admin@mediassist.uz", "password": "admin123"})
    assert r.status_code == 200
    admin_token = r.json()["token"]
    res = client.get("/api/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    assert isinstance(res.json(), list)
