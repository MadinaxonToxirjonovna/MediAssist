"""
Input validators for the diabetes prediction API.

Ranges follow the medical-impossibility rules from the research: critical
fields cannot be zero, and each feature has a plausible clinical band.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

# (min_inclusive, max_inclusive, allow_zero)
FEATURE_BOUNDS: Dict[str, Tuple[float, float, bool]] = {
    "Pregnancies": (0, 20, True),
    "Glucose": (40, 250, False),
    "BloodPressure": (40, 130, False),
    "SkinThickness": (5, 80, False),
    "Insulin": (15, 900, False),
    "BMI": (10, 60, False),
    "DiabetesPedigreeFunction": (0.05, 2.5, False),
    "Age": (10, 110, False),
}


def validate_features(features: Dict[str, float]) -> List[str]:
    """Return a list of human-readable error messages, empty if input is valid."""
    errors: List[str] = []
    for name, (lo, hi, allow_zero) in FEATURE_BOUNDS.items():
        if name not in features:
            errors.append(f"Missing field: {name}")
            continue
        value = features[name]
        if value is None:
            errors.append(f"{name}: value is required")
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            errors.append(f"{name}: must be a number")
            continue
        if not allow_zero and value <= 0:
            errors.append(
                f"{name}: medical value cannot be zero or negative"
            )
            continue
        if value < lo or value > hi:
            errors.append(
                f"{name}: out of plausible range [{lo}, {hi}] (got {value})"
            )
    return errors
