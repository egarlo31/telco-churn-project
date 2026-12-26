"""Data, folds and metrics shared by every model family in the benchmark.

Only the training split is ever read: the test split was already exposed and
the README forbids iterating on it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[1]
TRAIN_PATH = ROOT / "data" / "processed" / "splits" / "train.csv"

OUTER_SEEDS = (42, 2024, 7)  # same repeats as notebook 10
OUTER_FOLDS = 5
INNER_FOLDS = 4

NUMERIC = ["tenure", "MonthlyCharges", "TotalCharges"]
ENGINEERED = ["avg_charge", "charge_drift", "n_services", "charge_per_service"]
SERVICES = [
    "OnlineSecurity", "OnlineBackup", "DeviceProtection",
    "TechSupport", "StreamingTV", "StreamingMovies",
]


def load_train() -> tuple[pd.DataFrame, np.ndarray]:
    frame = pd.read_csv(TRAIN_PATH)
    return frame.drop(columns="Churn"), frame["Churn"].to_numpy(dtype=int)


def outer_splits(X, y, seed: int):
    cv = StratifiedKFold(n_splits=OUTER_FOLDS, shuffle=True, random_state=seed)
    return list(cv.split(X, y))


def inner_splits(X, y, seed: int):
    cv = StratifiedKFold(n_splits=INNER_FOLDS, shuffle=True, random_state=seed + 1000)
    return list(cv.split(X, y))


def add_features(X: pd.DataFrame, engineered: bool) -> pd.DataFrame:
    """Row-wise features only (nothing is fitted, so nothing can leak)."""
    X = X.copy()
    X["TotalCharges"] = X["TotalCharges"].fillna(0.0)
    if engineered:
        n_services = (X[SERVICES] == "Yes").sum(axis=1) + (X["PhoneService"] == "Yes")
        average = X["TotalCharges"] / X["tenure"].clip(lower=1)
        average = average.where(X["tenure"] > 0, X["MonthlyCharges"])
        X["avg_charge"] = average
        X["charge_drift"] = X["MonthlyCharges"] - average
        X["n_services"] = n_services.astype(float)
        X["charge_per_service"] = X["MonthlyCharges"] / (n_services + 1)
    return X


def numeric_columns(engineered: bool) -> list[str]:
    return NUMERIC + (ENGINEERED if engineered else [])


def categorical_columns(X: pd.DataFrame) -> list[str]:
    return [c for c in X.columns if c not in NUMERIC + ENGINEERED]


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def f1_threshold(y: np.ndarray, p: np.ndarray) -> float:
    grid = np.arange(0.05, 0.95, 0.01)
    return float(grid[np.argmax([f1_score(y, p >= t) for t in grid])])


def ece(y: np.ndarray, p: np.ndarray, n_bins: int = 15) -> float:
    bins = pd.qcut(pd.Series(p), q=n_bins, labels=False, duplicates="drop")
    frame = pd.DataFrame({"p": p, "y": y, "bin": bins})
    return float(sum(
        len(g) / len(frame) * abs(g["p"].mean() - g["y"].mean())
        for _, g in frame.groupby("bin")
    ))


def evaluate(y: np.ndarray, p: np.ndarray, tuned_decision: np.ndarray) -> dict:
    """`tuned_decision` uses, per outer fold, the F1 threshold of its inner folds."""
    hard = p >= 0.5
    return {
        "roc_auc": roc_auc_score(y, p),
        "pr_auc": average_precision_score(y, p),
        "brier": brier_score_loss(y, p),
        "log_loss": log_loss(y, np.clip(p, 1e-15, 1 - 1e-15)),
        "ece": ece(y, p),
        "accuracy@0.5": accuracy_score(y, hard),
        "precision@0.5": precision_score(y, hard),
        "recall@0.5": recall_score(y, hard),
        "f1@tuned": f1_score(y, tuned_decision),
        "precision@tuned": precision_score(y, tuned_decision),
        "recall@tuned": recall_score(y, tuned_decision),
    }
