"""
Data cleaning pipeline for the Pima Indians Diabetes dataset.

The raw dataset contains medical impossibilities (zeros in fields like
Glucose, BloodPressure, BMI, etc.) that must be removed before training.
This module produces a cleaned CSV ready for model training.
"""


# # clean_data.py — Asosiy tozalash jarayoni
# import pandas as pd
# import numpy as np

# CRITICAL_COLUMNS = ['Glucose', 'BloodPressure', 
#                     'SkinThickness', 'Insulin', 'BMI']

# def clean_dataset(df):
#     original_rows = len(df) 

#     # Kritik ustunlardagi nol qiymatli qatorlarni o'chirish
#     mask = (df[CRITICAL_COLUMNS] != 0).all(axis=1)
#     df = df.loc[mask].copy()

#     # Ekstremal outlierlarni IQR usuli bilan cheklash (1% dan 99% gacha)
#     for col in ['Glucose', 'BloodPressure', 
#                 'BMI', 'Age', 'Insulin',
#                 'SkinThickness', 'DiabetesPedigreeFunction']:
#         q1, q3 = df[col].quantile([0.01, 0.99])
#         df[col] = df[col].clip(lower=q1, upper=q3)

#     print(f'Tozalangan: {original_rows} -> {len(df)} qator')
#     # Natija: 768 → 392 qator
#     return df

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
RAW_PATH = DATA_DIR / "pima_raw.csv"
CLEAN_PATH = DATA_DIR / "pima_clean.csv"

COLUMNS = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age",
    "Outcome",
]

# Columns where a zero value is medically impossible.
CRITICAL_COLUMNS = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]

# Public mirrors of the Pima Indians Diabetes Database.
DATASET_URLS = [
    "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv",
    "https://raw.githubusercontent.com/npradaschnor/Pima-Indians-Diabetes-Dataset/master/diabetes.csv",
]


def download_raw_dataset(target: Path = RAW_PATH) -> pd.DataFrame:
    """Download the Pima Indians Diabetes dataset, fall back to synthetic data."""
    target.parent.mkdir(parents=True, exist_ok=True)

    for url in DATASET_URLS:
        try:
            print(f"[clean_data] Trying to download dataset from {url}")
            df = pd.read_csv(url, header=None)
            # Some mirrors include a header row.
            if df.iloc[0].astype(str).str.match(r"^[A-Za-z]").any():
                df = pd.read_csv(url)
            if df.shape[1] == len(COLUMNS):
                df.columns = COLUMNS
                df.to_csv(target, index=False)
                print(f"[clean_data] Saved raw dataset to {target}")
                return df
        except Exception as exc:  # noqa: BLE001
            print(f"[clean_data] Download failed: {exc}")

    print("[clean_data] Falling back to synthetic Pima-like dataset.")
    df = _generate_synthetic_pima(n_samples=768, seed=42)
    df.to_csv(target, index=False)
    return df


def _generate_synthetic_pima(n_samples: int = 768, seed: int = 42) -> pd.DataFrame:
    """Generate a synthetic dataset that mirrors the Pima dataset statistics.

    Used only when the real dataset cannot be downloaded (offline environments).
    Class distribution and feature ranges roughly match the original 768-row set.
    """
    rng = np.random.default_rng(seed)

    # Approximate the proportion of positive samples in the real dataset (~35%).
    outcome = (rng.random(n_samples) < 0.348).astype(int)

    # Sample features with class-conditional means/stds derived from public stats.
    def sample(mean_0: float, std_0: float, mean_1: float, std_1: float) -> np.ndarray:
        vals = np.where(
            outcome == 0,
            rng.normal(mean_0, std_0, n_samples),
            rng.normal(mean_1, std_1, n_samples),
        )
        return np.clip(vals, 0, None)

    df = pd.DataFrame(
        {
            "Pregnancies": np.clip(sample(3.3, 3.0, 4.9, 3.7).round(), 0, 17).astype(int),
            "Glucose": sample(110, 26, 141, 31).round(1),
            "BloodPressure": sample(68, 18, 70, 21).round(1),
            "SkinThickness": sample(19, 14, 22, 17).round(1),
            "Insulin": sample(68, 98, 100, 138).round(1),
            "BMI": sample(30.3, 7.7, 35.1, 7.3).round(1),
            "DiabetesPedigreeFunction": np.clip(
                sample(0.43, 0.30, 0.55, 0.37), 0.05, 2.5
            ).round(3),
            "Age": np.clip(sample(31, 11, 37, 11).round(), 21, 81).astype(int),
            "Outcome": outcome,
        }
    )

    # Inject ~10% zeros into critical columns to mimic the raw data quality.
    for col in CRITICAL_COLUMNS:
        mask = rng.random(n_samples) < 0.10
        df.loc[mask, col] = 0

    return df


def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the cleaning rules from the research:
    drop rows with zeros in critical medical columns and clip outliers.
    """
    original_rows = len(df)

    # Rule 1: drop rows with zero in any critical column.
    mask = (df[CRITICAL_COLUMNS] != 0).all(axis=1)
    df = df.loc[mask].copy()

    # Rule 2: clip extreme outliers using the IQR rule on numeric features.
    for col in [
        "Glucose",
        "BloodPressure",
        "SkinThickness",
        "Insulin",
        "BMI",
        "DiabetesPedigreeFunction",
        "Age",
    ]:
        q1, q3 = df[col].quantile([0.01, 0.99])
        df[col] = df[col].clip(lower=q1, upper=q3)

    df.reset_index(drop=True, inplace=True)
    print(
        f"[clean_data] Cleaned dataset: {original_rows} -> {len(df)} rows "
        f"({original_rows - len(df)} removed)"
    )
    return df


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if RAW_PATH.exists():
        print(f"[clean_data] Loading existing raw dataset from {RAW_PATH}")
        raw_df = pd.read_csv(RAW_PATH)
        if list(raw_df.columns) != COLUMNS:
            raw_df.columns = COLUMNS
    else:
        raw_df = download_raw_dataset()

    cleaned = clean_dataset(raw_df)
    cleaned.to_csv(CLEAN_PATH, index=False)
    print(f"[clean_data] Wrote cleaned dataset to {CLEAN_PATH}")
    print(cleaned.describe().round(2))


if __name__ == "__main__":
    sys.exit(main())
