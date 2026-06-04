"""
Bridge between the FastAPI app and the ml_model.predict module.
Adds the project root to sys.path so the backend can import the ML package.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make `ml_model` importable when launching uvicorn from any working dir.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.predict import DiabetesModel, PredictionResult, get_model  # noqa: E402

__all__ = ["DiabetesModel", "PredictionResult", "get_model"]
