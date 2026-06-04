"""
Model training pipeline.

Trains Logistic Regression, Random Forest, and SVM on the cleaned Pima dataset,
performs 5-fold cross validation, then picks the best model by F1-score on the
held-out test set. Saves the chosen model + the fitted scaler as .pkl artifacts.

Selection rule (per the medical-trust requirements):
    - Default to Logistic Regression for interpretability.
    - Switch to a more complex model ONLY if its test-set accuracy beats LR by
      more than 3 percentage points.
"""





# # train_model.py — Train/Test bo'linishi
# from sklearn.model_selection import train_test_split
# from sklearn.preprocessing import StandardScaler

# X = df[FEATURE_COLUMNS].values   # 8 ta xususiyat
# y = df['Outcome'].values          # 0 yoki 1

# # 80% train, 20% test
# # stratify — sinf nisbatini saqlaydi
# X_train, X_test, y_train, y_test = train_test_split(
#     X, y, test_size=0.2, random_state=42, stratify=y
# )

# # Xususiyatlarni normallashtirish — StandardScaler
# # Har bir xususiyat o'rtacha=0, std=1 ga keltiriladi
# scaler = StandardScaler().fit(X_train)
# X_train_s = scaler.transform(X_train)  # 313 yozuv
# X_test_s  = scaler.transform(X_test)   # 79 yozuv













from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path
from typing import Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
CLEAN_PATH = DATA_DIR / "pima_clean.csv"
MODEL_PATH = BASE_DIR / "diabetes_model.pkl"
SCALER_PATH = BASE_DIR / "scaler.pkl"
METRICS_PATH = BASE_DIR / "metrics.json"

FEATURE_COLUMNS = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
]
TARGET_COLUMN = "Outcome"

RANDOM_STATE = 42

CANDIDATES = {
    "logistic_regression": LogisticRegression(
        max_iter=1000, C=1.0, solver="liblinear", random_state=RANDOM_STATE
    ),
    "random_forest": RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        min_samples_split=5,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    ),
    "svm": SVC(C=1.0, kernel="rbf", probability=True, random_state=RANDOM_STATE),
}


def load_data() -> pd.DataFrame:
    if not CLEAN_PATH.exists():
        print("[train_model] Cleaned data missing. Running clean_data first.")
        # Works both when imported as a package (ml_model.clean_data, e.g. via
        # run.py) and when this file is run directly from inside ml_model/.
        try:
            from ml_model.clean_data import main as clean_main  # noqa: WPS433
        except ModuleNotFoundError:
            import sys

            sys.path.insert(0, str(BASE_DIR))
            from clean_data import main as clean_main  # noqa: WPS433

        clean_main()
    return pd.read_csv(CLEAN_PATH)


def evaluate(model, X_test, y_test) -> Dict[str, float]:
    preds = model.predict(X_test)
    probs = (
        model.predict_proba(X_test)[:, 1]
        if hasattr(model, "predict_proba")
        else preds.astype(float)
    )
    tn, fp, fn, tp = confusion_matrix(y_test, preds).ravel()
    specificity = tn / (tn + fp) if (tn + fp) else 0.0
    return {
        "accuracy": float(accuracy_score(y_test, preds)),
        "precision": float(precision_score(y_test, preds, zero_division=0)),
        "recall_sensitivity": float(recall_score(y_test, preds, zero_division=0)),
        "specificity": float(specificity),
        "f1": float(f1_score(y_test, preds, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, probs)),
    }


def pick_best(results: Dict[str, Dict[str, float]]) -> str:
    """Prefer Logistic Regression unless another model is >3% better on accuracy."""
    lr_acc = results["logistic_regression"]["accuracy"]
    best_name = "logistic_regression"
    best_acc = lr_acc
    for name, metrics in results.items():
        if name == "logistic_regression":
            continue
        if metrics["accuracy"] - lr_acc > 0.03 and metrics["accuracy"] > best_acc:
            best_name = name
            best_acc = metrics["accuracy"]
    return best_name


def main() -> int:
    df = load_data()
    X = df[FEATURE_COLUMNS].values
    y = df[TARGET_COLUMN].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    scaler = StandardScaler().fit(X_train)
    X_train_s = scaler.transform(X_train)
    X_test_s = scaler.transform(X_test)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    results: Dict[str, Dict[str, float]] = {}
    fitted = {}

    for name, model in CANDIDATES.items():
        cv_scores = cross_val_score(model, X_train_s, y_train, cv=cv, scoring="accuracy")
        model.fit(X_train_s, y_train)
        metrics = evaluate(model, X_test_s, y_test)
        metrics["cv_accuracy_mean"] = float(cv_scores.mean())
        metrics["cv_accuracy_std"] = float(cv_scores.std())
        results[name] = metrics
        fitted[name] = model
        print(
            f"[train_model] {name:<22} "
            f"acc={metrics['accuracy']:.3f} f1={metrics['f1']:.3f} "
            f"sens={metrics['recall_sensitivity']:.3f} "
            f"spec={metrics['specificity']:.3f} "
            f"auc={metrics['roc_auc']:.3f}"
        )

    best_name = pick_best(results)
    best_model = fitted[best_name]
    print(f"[train_model] Selected model: {best_name}")

    if results[best_name]["accuracy"] < 0.75:
        print(
            f"[train_model] WARNING: best accuracy "
            f"{results[best_name]['accuracy']:.3f} is below the 0.75 target."
        )

    joblib.dump(best_model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    # Feature importance for interpretability (linear coefs or RF importances).
    feature_importance = None
    if hasattr(best_model, "coef_"):
        coefs = best_model.coef_[0]
        feature_importance = {
            name: float(coef) for name, coef in zip(FEATURE_COLUMNS, coefs)
        }
    elif hasattr(best_model, "feature_importances_"):
        feature_importance = {
            name: float(imp)
            for name, imp in zip(FEATURE_COLUMNS, best_model.feature_importances_)
        }

    summary = {
        "best_model": best_name,
        "trained_on_samples": int(len(df)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "feature_columns": FEATURE_COLUMNS,
        "metrics": results,
        "selected_metrics": results[best_name],
        "feature_importance": feature_importance,
    }
    METRICS_PATH.write_text(json.dumps(summary, indent=2))
    print(f"[train_model] Saved model -> {MODEL_PATH}")
    print(f"[train_model] Saved scaler -> {SCALER_PATH}")
    print(f"[train_model] Saved metrics -> {METRICS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
