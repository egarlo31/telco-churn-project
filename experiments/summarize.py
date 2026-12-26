"""Aggregate cached folds into one table, including ensembles.

Ensembles are honest: weights are learned on the inner out-of-fold predictions
and applied to the outer fold. Usage: python -m experiments.summarize
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
)

from experiments.common import (
    OUTER_SEEDS,
    ROOT,
    evaluate,
    f1_threshold,
    load_train,
    logit,
    outer_splits,
)
from experiments.run_benchmark import CACHE, CLASSICAL, NEURAL

RESULTS_PATH = ROOT / "data" / "processed" / "architecture_benchmark.csv"
CONFIGS_PATH = ROOT / "data" / "processed" / "architecture_benchmark_configs.json"
N_BOOTSTRAP = 2000


def load(family: str, seed: int, fold: int):
    with np.load(CACHE / f"{family}_{seed}_{fold}.npz") as data:
        return data["inner"], data["outer"], json.loads(str(data["config"]))


def mean_logit(columns: list[np.ndarray]) -> np.ndarray:
    return 1 / (1 + np.exp(-np.mean([logit(c) for c in columns], axis=0)))


def main() -> None:
    X, y = load_train()
    everything = ["served", *CLASSICAL, *NEURAL]
    averages = {"avg_neural": NEURAL, "avg_classical": CLASSICAL, "avg_all": CLASSICAL + NEURAL}
    names = [*everything, *averages, "stacking_logreg"]
    prob = {n: np.empty((len(OUTER_SEEDS), len(y))) for n in names}
    decision = {n: np.empty((len(OUTER_SEEDS), len(y)), dtype=bool) for n in names}
    configs: dict[str, list] = {n: [] for n in everything[1:]}

    for s, seed in enumerate(OUTER_SEEDS):
        for fold, (train_idx, out_idx) in enumerate(outer_splits(X, y, seed)):
            inner, outer = {}, {}
            for family in everything:
                inner[family], outer[family], config = load(family, seed, fold)
                if family in configs:
                    configs[family].append(config)
            for name, members in averages.items():
                inner[name] = mean_logit([inner[m] for m in members])
                outer[name] = mean_logit([outer[m] for m in members])
            stack_in = np.column_stack([logit(inner[m]) for m in everything])
            stack_out = np.column_stack([logit(outer[m]) for m in everything])
            stacker = LogisticRegression(C=0.01, max_iter=5000).fit(stack_in, y[train_idx])
            inner["stacking_logreg"] = stacker.predict_proba(stack_in)[:, 1]
            outer["stacking_logreg"] = stacker.predict_proba(stack_out)[:, 1]
            for name in names:
                prob[name][s, out_idx] = outer[name]
                threshold = f1_threshold(y[train_idx], inner[name])
                decision[name][s, out_idx] = outer[name] >= threshold

    table = pd.DataFrame({
        n: pd.DataFrame([evaluate(y, prob[n][s], decision[n][s])
                         for s in range(len(OUTER_SEEDS))]).mean() for n in names
    }).T

    # Paired bootstrap over customers of (model - served), averaged over seeds.
    deltas = {
        "roc_auc": lambda t, p: roc_auc_score(t, p),
        "pr_auc": lambda t, p: average_precision_score(t, p),
        "brier": lambda t, p: brier_score_loss(t, p),
        "accuracy": lambda t, p: accuracy_score(t, p >= 0.5),
    }
    rng = np.random.default_rng(42)
    samples = [rng.integers(0, len(y), len(y)) for _ in range(N_BOOTSTRAP)]
    boot = {
        n: {m: np.array([np.mean([f(y[i], prob[n][s, i]) for s in range(len(OUTER_SEEDS))])
                         for i in samples]) for m, f in deltas.items()}
        for n in names
    }
    for n in names:
        for m in deltas:
            low, high = np.percentile(boot[n][m] - boot["served"][m], [2.5, 97.5])
            table.loc[n, [f"d_{m}_low", f"d_{m}_high"]] = low, high

    table.index.name = "model"
    table = table.sort_values("log_loss")
    table.round(6).to_csv(RESULTS_PATH)
    CONFIGS_PATH.write_text(json.dumps(configs, indent=1) + "\n")
    print(table.round(4).to_string())


if __name__ == "__main__":
    main()
