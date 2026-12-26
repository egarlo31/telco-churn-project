"""Do the engineered features beat the served model?

The ablation in features.py compares feature groups on the same folds, so its
best row is optimistic. Here the group and C are chosen on inner folds only,
and every candidate is compared with the served model on the same outer folds.

Usage: python -m experiments.feature_candidates (needs the cached "served" folds)
"""

from __future__ import annotations

import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.compose import make_column_selector, make_column_transformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from experiments.classical import served_model
from experiments.common import (
    OUTER_FOLDS,
    OUTER_SEEDS,
    ROOT,
    evaluate,
    f1_threshold,
    inner_splits,
    load_train,
    outer_splits,
)
from experiments.features import GROUPS, engineer
from experiments.run_benchmark import CPU_JOBS, cache_path
from experiments.summarize import mean_logit

RESULTS_PATH = ROOT / "data" / "processed" / "feature_candidates.csv"
FEATURE_SETS = [(), *((g,) for g in GROUPS), ("lifecycle", "interactions"), tuple(GROUPS)]
C_GRID = [0.03, 0.1, 0.3, 1.0]
METRICS = {
    "roc_auc": roc_auc_score,
    "pr_auc": average_precision_score,
    "brier": brier_score_loss,
    "log_loss": log_loss,
    "accuracy": lambda y, p: accuracy_score(y, p >= 0.5),
}


def with_encoder(classifier):
    return make_pipeline(make_column_transformer(
        (StandardScaler(), make_column_selector(dtype_include="number")),
        (OneHotEncoder(handle_unknown="ignore", sparse_output=False),
         make_column_selector(dtype_exclude="number"))), classifier)


def fit_and_predict(model, X_tr, y_tr, X_out, splits):
    """Inner out-of-fold predictions and outer predictions after a full refit."""
    inner = np.empty(len(y_tr))
    for fit, val in splits:
        inner[val] = model.fit(X_tr.iloc[fit], y_tr[fit]).predict_proba(X_tr.iloc[val])[:, 1]
    return inner, model.fit(X_tr, y_tr).predict_proba(X_out)[:, 1]


def run_fold(task):
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    seed, fold = task
    X, y = load_train()
    train_idx, out_idx = outer_splits(X, y, seed)[fold]
    y_tr = y[train_idx]
    splits = inner_splits(X.iloc[train_idx], y_tr, seed)

    def candidate(model, groups):
        data = engineer(X, groups)
        return fit_and_predict(model, data.iloc[train_idx], y_tr, data.iloc[out_idx], splits)

    with np.load(cache_path("served", seed, fold)) as saved:
        result = {"served": (saved["inner"], saved["outer"])}
    served_classifier = served_model().named_steps["classifier"]
    result["served+lifecycle"] = candidate(with_encoder(served_classifier), ("lifecycle",))

    best_score, chosen = np.inf, None
    for groups in FEATURE_SETS:
        for c in C_GRID:
            prediction = candidate(with_encoder(LogisticRegression(C=c, max_iter=5000)), groups)
            score = log_loss(y_tr, prediction[0])
            if score < best_score:
                best_score, chosen = score, (groups, c)
                result["logreg+features"] = prediction
    result["served+logreg average"] = tuple(
        mean_logit([a, b]) for a, b in zip(result["served"], result["logreg+features"], strict=True))
    return seed, fold, chosen, result


def main() -> None:
    X, y = load_train()
    prob, decision, choices = {}, {}, []
    tasks = [(seed, fold) for seed in OUTER_SEEDS for fold in range(OUTER_FOLDS)]
    with ProcessPoolExecutor(CPU_JOBS) as pool:
        for seed, fold, chosen, result in pool.map(run_fold, tasks):
            choices.append(chosen)
            train_idx, out_idx = outer_splits(X, y, seed)[fold]
            s = OUTER_SEEDS.index(seed)
            for name, (inner, outer) in result.items():
                shape = (len(OUTER_SEEDS), len(y))
                prob.setdefault(name, np.empty(shape))[s, out_idx] = outer
                decision.setdefault(name, np.empty(shape, dtype=bool))[s, out_idx] = (
                    outer >= f1_threshold(y[train_idx], inner))

    # Paired bootstrap over customers of (candidate - served).
    rng = np.random.default_rng(42)
    samples = [rng.integers(0, len(y), len(y)) for _ in range(2000)]
    boot = {(n, m): np.array([np.mean([f(y[i], p[i]) for p in prob[n]]) for i in samples])
            for n in prob for m, f in METRICS.items()}
    rows = []
    for name, repeats in prob.items():
        row = pd.DataFrame([
            evaluate(y, p, d) for p, d in zip(repeats, decision[name], strict=True)])
        row = {"model": name, **row.mean()}
        for m in METRICS:
            delta = boot[name, m] - boot["served", m]
            row[f"d_{m}_low"], row[f"d_{m}_high"] = np.percentile(delta, [2.5, 97.5])
        rows.append(row)
    table = pd.DataFrame(rows).set_index("model")
    table.round(6).to_csv(RESULTS_PATH)
    print(table.T.round(4).to_string())
    print(pd.Series(choices).value_counts().to_string())


if __name__ == "__main__":
    main()
