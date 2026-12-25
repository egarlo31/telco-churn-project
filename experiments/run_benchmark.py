"""Nested cross-validation of one or more model families.

For each outer fold, every candidate configuration is scored by log loss on
inner folds; the winner's inner models are averaged to predict the outer fold.
The outer fold plays no part in tuning, early stopping or thresholds.

Usage: python -m experiments.run_benchmark [family ...] [--configs N] [--jobs N]
       [--device mps|cpu]
Neural families default to MPS when available; classical ones always use the CPU.
Results are cached per fold, so an interrupted run resumes. Delete
experiments/cache/ after changing the models or --configs.
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")  # parallelism is per process

import argparse
import json
import multiprocessing as mp
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from sklearn.metrics import log_loss

from experiments.common import (
    OUTER_FOLDS,
    OUTER_SEEDS,
    inner_splits,
    load_train,
    outer_splits,
)

CACHE = Path(__file__).parent / "cache"
NEURAL = ["mlp", "mlp_plr", "resnet", "dcnv2", "ft_transformer", "tabm"]
CLASSICAL = ["logreg_spline", "extra_trees", "lightgbm", "xgboost", "catboost"]


def run_fold(family: str, seed: int, fold: int, n_configs: int, device: str) -> str:
    started = time.time()
    X, y = load_train()
    train_idx, out_idx = outer_splits(X, y, seed)[fold]
    X_tr, y_tr, X_out = X.iloc[train_idx], y[train_idx], X.iloc[out_idx]
    splits = inner_splits(X_tr, y_tr, seed)

    if family == "served":
        from sklearn.model_selection import cross_val_predict

        from experiments.classical import served_model
        inner = cross_val_predict(served_model(), X_tr, y_tr, cv=splits, method="predict_proba")[:, 1]
        outer = served_model().fit(X_tr, y_tr).predict_proba(X_out)[:, 1]
        config = {}
    else:
        extra = {}
        if family in NEURAL:
            extra["device"] = device
            import torch

            from experiments import neural as module
            torch.set_num_threads(1)
        else:
            from experiments import classical as module
        rng = np.random.default_rng(0)  # same candidates in every fold
        best = None
        for _ in range(n_configs):
            candidate = module.sample_config(family, rng)
            oof, outs = np.empty(len(y_tr)), []
            for i, (fit, val) in enumerate(splits):
                oof[val], out = module.fit_predict(
                    family, candidate, X_tr.iloc[fit], y_tr[fit],
                    X_tr.iloc[val], y_tr[val], X_out, seed=seed + 10 * fold + i, **extra)
                outs.append(out)
            score = log_loss(y_tr, np.clip(oof, 1e-6, 1 - 1e-6))
            if best is None or score < best[0]:
                best = (score, candidate, oof, np.mean(outs, axis=0))
        _, config, inner, outer = best

    np.savez(CACHE / f"{family}_{seed}_{fold}.npz", inner=inner, outer=outer,
             config=json.dumps(config), n_configs=n_configs,
             device=device if family in NEURAL else "cpu")
    return f"{family} seed={seed} fold={fold} {time.time() - started:.0f}s {config}"


def default_device() -> str:
    import torch

    return "mps" if torch.backends.mps.is_available() else "cpu"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("families", nargs="*", default=["served", *CLASSICAL, *NEURAL])
    parser.add_argument("--configs", type=int, default=8)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--device", choices=["mps", "cpu"], default=default_device())
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)

    # Fresh process per task: torch and the boosting libraries never share one.
    with ProcessPoolExecutor(args.jobs, mp_context=mp.get_context("spawn"),
                             max_tasks_per_child=1) as pool:
        futures = [
            pool.submit(run_fold, family, seed, fold, args.configs, args.device)
            for family in args.families for seed in OUTER_SEEDS for fold in range(OUTER_FOLDS)
            if not (CACHE / f"{family}_{seed}_{fold}.npz").exists()
        ]
        for i, future in enumerate(as_completed(futures), 1):
            print(f"[{i}/{len(futures)}] {future.result()}", flush=True)


if __name__ == "__main__":
    main()
