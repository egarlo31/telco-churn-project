"""Nested cross-validation of one or more model families.

For each outer fold, every candidate configuration is scored by log loss on
inner folds; the winner's inner models are averaged to predict the outer fold.
The outer fold plays no part in tuning, early stopping or thresholds.

Usage: python -m experiments.run_benchmark [family ...] [--configs N] [--device mps|cpu]

Neural families train on the Apple GPU (Metal/MPS) when available; the others
have no Metal backend and use one CPU core per fold. Results are cached per
fold, so an interrupted run resumes. Delete experiments/cache/ after changing
the models or --configs.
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
from sklearn.model_selection import cross_val_predict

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

CPU_JOBS = max(1, (os.cpu_count() or 2) - 2)
MPS_JOBS = 2  # measured on an M5: two processes already saturate the GPU


def cache_path(family: str, seed: int, fold: int) -> Path:
    return CACHE / f"{family}_{seed}_{fold}.npz"


def fit_served(X_tr, y_tr, X_out, splits):
    from experiments.classical import served_model

    inner = cross_val_predict(served_model(), X_tr, y_tr, cv=splits, method="predict_proba")[:, 1]
    return {}, inner, served_model().fit(X_tr, y_tr).predict_proba(X_out)[:, 1]


def tune(family, X_tr, y_tr, X_out, splits, n_configs, seed, device):
    """Return the best configuration with its inner OOF and outer predictions."""
    if family in NEURAL:
        import torch

        from experiments import neural as module
        torch.set_num_threads(1)
        extra = {"device": device}
    else:
        from experiments import classical as module
        extra = {}

    rng = np.random.default_rng(0)  # same candidates in every fold
    best_score, best = np.inf, None
    for _ in range(n_configs):
        config = module.sample_config(family, rng)
        inner, outer = np.empty(len(y_tr)), []
        for i, (fit, val) in enumerate(splits):
            inner[val], out = module.fit_predict(
                family, config, X_tr.iloc[fit], y_tr[fit], X_tr.iloc[val], y_tr[val],
                X_out, seed=seed + i, **extra)
            outer.append(out)
        score = log_loss(y_tr, np.clip(inner, 1e-6, 1 - 1e-6))
        if score < best_score:
            best_score, best = score, (config, inner, np.mean(outer, axis=0))
    return best


def run_fold(family: str, seed: int, fold: int, n_configs: int, device: str) -> str:
    started = time.time()
    X, y = load_train()
    train_idx, out_idx = outer_splits(X, y, seed)[fold]
    X_tr, y_tr, X_out = X.iloc[train_idx], y[train_idx], X.iloc[out_idx]
    splits = inner_splits(X_tr, y_tr, seed)

    if family == "served":
        config, inner, outer = fit_served(X_tr, y_tr, X_out, splits)
    else:
        config, inner, outer = tune(
            family, X_tr, y_tr, X_out, splits, n_configs, seed + 10 * fold, device)

    # Rename at the end so that an interruption never leaves a truncated fold.
    path = cache_path(family, seed, fold)
    partial = path.with_suffix(".partial")
    with partial.open("wb") as file:
        np.savez(file, inner=inner, outer=outer, config=json.dumps(config),
                 n_configs=n_configs, device=device)
    partial.replace(path)
    return f"{family} seed={seed} fold={fold} {device} {time.time() - started:.0f}s {config}"


def run_families(families: list[str], n_configs: int, device: str, jobs: int) -> None:
    pending = [
        (family, seed, fold)
        for family in families for seed in OUTER_SEEDS for fold in range(OUTER_FOLDS)
        if not cache_path(family, seed, fold).exists()
    ]
    if not pending:
        return
    print(f"{len(pending)} folds on {device}, {jobs} processes", flush=True)
    # Fresh process per task: torch and the boosting libraries never share one.
    with ProcessPoolExecutor(jobs, mp_context=mp.get_context("spawn"),
                             max_tasks_per_child=1) as pool:
        futures = [pool.submit(run_fold, *task, n_configs, device) for task in pending]
        for i, future in enumerate(as_completed(futures), 1):
            print(f"[{i}/{len(futures)}] {future.result()}", flush=True)


def default_device() -> str:
    # Local import: torch must not be loaded in the LightGBM/XGBoost processes
    # (each ships its own OpenMP), and it is an optional dependency.
    import torch

    return "mps" if torch.backends.mps.is_available() else "cpu"


def parse_args() -> argparse.Namespace:
    everything = ["served", *CLASSICAL, *NEURAL]
    parser = argparse.ArgumentParser()
    parser.add_argument("families", nargs="*", metavar="family", help=", ".join(everything))
    parser.add_argument("--configs", type=int, default=12)
    parser.add_argument("--device", choices=["mps", "cpu"], help="for the neural families")
    args = parser.parse_args()
    args.families = args.families or everything
    if unknown := set(args.families) - set(everything):
        parser.error(f"unknown families: {sorted(unknown)}")
    return args


def main() -> None:
    args = parse_args()
    CACHE.mkdir(exist_ok=True)

    classical = [f for f in args.families if f not in NEURAL]
    run_families(classical, args.configs, "cpu", CPU_JOBS)

    neural = [f for f in args.families if f in NEURAL]
    if neural:
        device = args.device or default_device()
        jobs = MPS_JOBS if device == "mps" else CPU_JOBS
        run_families(neural, args.configs, device, jobs)


if __name__ == "__main__":
    main()
