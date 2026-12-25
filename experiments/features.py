"""Feature engineering by hypothesis, with an ablation of every group.

All features are computed row by row: nothing is fitted, so there is no leakage
and serving would compute exactly the same values.

Usage: python -m experiments.features
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from experiments.common import OUTER_SEEDS, ROOT, SERVICES, load_train, outer_splits

RESULTS_PATH = ROOT / "data" / "processed" / "feature_ablation.csv"
PROTECTION = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport"]
STREAMING = ["StreamingTV", "StreamingMovies"]


def lifecycle(X):
    """Risk falls quickly in the first months, then flattens."""
    return {"log_tenure": np.log1p(X["tenure"]), "first_month": X["tenure"] <= 1}


def services(X):
    """Each protection add-on ties the customer in; streaming barely does."""
    return {
        "n_protection": (X[PROTECTION] == "Yes").sum(axis=1),
        "n_streaming": (X[STREAMING] == "Yes").sum(axis=1),
        "unprotected_internet": (X["InternetService"] != "No")
        & (X[PROTECTION] != "Yes").all(axis=1),
    }


def commitment(X):
    """Friction to leave: a contract term and automatic payment."""
    months = X["Contract"].map({"Month-to-month": 1, "One year": 12, "Two year": 24})
    return {
        "contract_months": months,
        "autopay": X["PaymentMethod"].str.contains("automatic"),
    }


def interactions(X):
    """Combinations whose churn is well above that of each part."""
    monthly = X["Contract"] == "Month-to-month"
    fiber = X["InternetService"] == "Fiber optic"
    return {
        "monthly_fiber": monthly & fiber,
        "monthly_log_tenure": monthly * np.log1p(X["tenure"]),
        "fiber_log_tenure": fiber * np.log1p(X["tenure"]),
        "monthly_echeck": monthly & (X["PaymentMethod"] == "Electronic check"),
    }


def charges(X):
    """Price changes over time and price per contracted service."""
    average = (X["TotalCharges"] / X["tenure"].clip(lower=1)).where(
        X["tenure"] > 0, X["MonthlyCharges"])
    n = (X[SERVICES] == "Yes").sum(axis=1) + (X["PhoneService"] == "Yes")
    return {
        "charge_drift": X["MonthlyCharges"] - average,
        "charge_per_service": X["MonthlyCharges"] / (n + 1),
    }


GROUPS = {f.__name__: f for f in (lifecycle, services, commitment, interactions, charges)}


def engineer(X: pd.DataFrame, groups=tuple(GROUPS)) -> pd.DataFrame:
    X = X.copy()
    X["TotalCharges"] = X["TotalCharges"].fillna(0.0)
    new = {k: v.astype(float) for g in groups for k, v in GROUPS[g](X).items()}
    return X.assign(**new)


def main() -> None:
    from lightgbm import LGBMClassifier
    from sklearn.compose import make_column_selector, make_column_transformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (
        accuracy_score,
        average_precision_score,
        log_loss,
        roc_auc_score,
    )
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    X, y = load_train()
    # Fixed hyperparameters: only the features change between rows.
    models = {
        "logreg": LogisticRegression(C=0.1, max_iter=5000),
        "lightgbm": LGBMClassifier(
            n_estimators=300, learning_rate=0.02, max_depth=4, num_leaves=15,
            colsample_bytree=0.5, reg_lambda=5, random_state=42, deterministic=True,
            force_col_wise=True, n_jobs=1, verbose=-1),
    }
    sets = {"original": (), **{f"+{g}": (g,) for g in GROUPS}, "+all": tuple(GROUPS)}
    sets |= {f"all-{g}": tuple(o for o in GROUPS if o != g) for g in GROUPS}
    metrics = {
        "roc_auc": roc_auc_score, "pr_auc": average_precision_score, "log_loss": log_loss,
        "accuracy": lambda t, p: accuracy_score(t, p >= 0.5),
    }
    samples = [np.random.default_rng(i).integers(0, len(y), len(y)) for i in range(1000)]

    rows = []
    for model_name, model in models.items():
        reference = None
        for set_name, groups in sets.items():
            data = engineer(X, groups)
            prob = np.empty((len(OUTER_SEEDS), len(y)))
            for s, seed in enumerate(OUTER_SEEDS):
                for fit, out in outer_splits(X, y, seed):
                    pipe = make_pipeline(make_column_transformer(
                        (StandardScaler(), make_column_selector(dtype_include="number")),
                        (OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                         make_column_selector(dtype_exclude="number")),
                        verbose_feature_names_out=False).set_output(transform="pandas"), model)
                    prob[s, out] = pipe.fit(data.iloc[fit], y[fit]).predict_proba(
                        data.iloc[out])[:, 1]
            row = {"model": model_name, "features": set_name}
            row |= {m: np.mean([f(y, p) for p in prob]) for m, f in metrics.items()}
            boot = np.array([np.mean([roc_auc_score(y[i], p[i]) for p in prob]) for i in samples])
            reference = boot if reference is None else reference
            row["d_auc_low"], row["d_auc_high"] = np.percentile(boot - reference, [2.5, 97.5])
            rows.append(row)
            print({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}, flush=True)
    pd.DataFrame(rows).round(6).to_csv(RESULTS_PATH, index=False)


if __name__ == "__main__":
    main()
