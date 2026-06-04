"""
Standalone prediction helper used by the FastAPI backend.

Loads the trained model + scaler from disk and exposes a `predict_one` function
that the API layer can call. Keeps inference logic out of the web layer.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np

BASE_DIR = Path(__file__).parent
MODEL_PATH = BASE_DIR / "diabetes_model.pkl"
SCALER_PATH = BASE_DIR / "scaler.pkl"
METRICS_PATH = BASE_DIR / "metrics.json"

FEATURE_ORDER: List[str] = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
]


@dataclass
class PredictionResult:
    prediction: int
    confidence: float
    risk_level: str
    probability_diabetic: float
    probability_healthy: float


class DiabetesModel:
    """Wrapper around the persisted scikit-learn model + scaler."""

    def __init__(self) -> None:
        if not MODEL_PATH.exists() or not SCALER_PATH.exists():
            raise FileNotFoundError(
                "Model artifacts not found. Run `python ml_model/train_model.py` first."
            )
        self.model = joblib.load(MODEL_PATH)
        self.scaler = joblib.load(SCALER_PATH)
        self.metadata = self._load_metadata()

    @staticmethod
    def _load_metadata() -> Dict:
        if METRICS_PATH.exists():
            return json.loads(METRICS_PATH.read_text())
        return {}

    def predict_one(self, features: Dict[str, float]) -> PredictionResult:
        row = np.array([[features[name] for name in FEATURE_ORDER]], dtype=float)
        scaled = self.scaler.transform(row)

        if hasattr(self.model, "predict_proba"):
            probs = self.model.predict_proba(scaled)[0]
            prob_diabetic = float(probs[1])
        else:
            # Fallback: decision function -> sigmoid.
            score = self.model.decision_function(scaled)[0]
            prob_diabetic = float(1 / (1 + np.exp(-score)))

        prediction = int(prob_diabetic >= 0.5)
        confidence = prob_diabetic if prediction == 1 else 1 - prob_diabetic
        risk_level = self._risk_band(prob_diabetic)

        return PredictionResult(
            prediction=prediction,
            confidence=round(confidence, 4),
            risk_level=risk_level,
            probability_diabetic=round(prob_diabetic, 4),
            probability_healthy=round(1 - prob_diabetic, 4),
        )

    @staticmethod
    def _risk_band(prob_diabetic: float) -> str:
        if prob_diabetic < 0.25:
            return "low"
        if prob_diabetic < 0.5:
            return "moderate"
        if prob_diabetic < 0.75:
            return "high"
        return "very_high"


_singleton: DiabetesModel | None = None


def get_model() -> DiabetesModel:
    """Lazy singleton used by the API layer."""
    global _singleton
    if _singleton is None:
        _singleton = DiabetesModel()
    return _singleton


if __name__ == "__main__":
    # Quick smoke test from CLI.
    sample = {
        "Pregnancies": 2,
        "Glucose": 130,
        "BloodPressure": 78,
        "SkinThickness": 25,
        "Insulin": 90,
        "BMI": 31.5,
        "DiabetesPedigreeFunction": 0.45,
        "Age": 35,
    }
    result = get_model().predict_one(sample)
    print(result)
