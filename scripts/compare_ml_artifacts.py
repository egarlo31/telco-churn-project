#!/usr/bin/env python
"""Compare ML artifacts from two repository trees with documented tolerances.

Usage: compare_ml_artifacts.py <reference-root> <candidate-root>

Exit code 0 only when every comparison is within tolerance. Exact equality is
never required for floating-point values, because BLAS/LightGBM reductions can
differ across hardware.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

# Documented tolerances (see docs/VALIDATION_REPORT.md).
TOLERANCES = {
    "split_frames": "exact (data integrity)",
    "oof_probability_max_abs": 1e-3,
    "roc_auc_abs": 1e-3,
    "average_precision_abs": 1e-3,
    "brier_abs": 1e-3,
    "ece_abs": 1e-2,
    "threshold_abs": 0.02,
    "shap_relative": 0.05,
    "served_probability_max_abs": 1e-3,
}

failures: list[str] = []


def check(name: str, condition: bool, detail: str) -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {name} - {detail}")
    if not condition:
        failures.append(name)


def ece(probabilities, y_true, n_bins: int = 15) -> float:
    bins = pd.qcut(pd.Series(probabilities), q=n_bins, labels=False, duplicates="drop")
    frame = pd.DataFrame({"p": probabilities, "y": y_true, "bin": bins})
    return float(
        sum(
            len(group) / len(frame) * abs(group.p.mean() - group.y.mean())
            for _, group in frame.groupby("bin")
        )
    )


def main() -> int:
    reference = Path(sys.argv[1]).resolve()
    candidate = Path(sys.argv[2]).resolve()

    from sklearn.metrics import (
        average_precision_score,
        brier_score_loss,
        roc_auc_score,
    )

    # 1. Splits must be identical.
    for split in ["train.csv", "test.csv"]:
        left = pd.read_csv(reference / "data" / "processed" / "splits" / split)
        right = pd.read_csv(candidate / "data" / "processed" / "splits" / split)
        try:
            pd.testing.assert_frame_equal(left, right, check_exact=False, rtol=0, atol=1e-9)
            check(f"split {split}", True, "identical")
        except AssertionError as exc:
            check(f"split {split}", False, str(exc).splitlines()[0])

    # 2. OOF probabilities.
    left_oof = pd.read_csv(reference / "artifacts" / "oof_predictions.csv")
    right_oof = pd.read_csv(candidate / "artifacts" / "oof_predictions.csv")
    max_diff = float(np.abs(left_oof["y_prob"] - right_oof["y_prob"]).max())
    check(
        "OOF probability",
        max_diff <= TOLERANCES["oof_probability_max_abs"],
        f"max abs diff {max_diff:.2e} (tolerance {TOLERANCES['oof_probability_max_abs']})",
    )
    y = left_oof["y_true"].to_numpy()
    for metric, function in [("roc_auc", roc_auc_score), ("average_precision", average_precision_score)]:
        left_value = function(y, left_oof["y_prob"])
        right_value = function(y, right_oof["y_prob"])
        check(
            f"OOF {metric}",
            abs(left_value - right_value) <= TOLERANCES[f"{metric}_abs"],
            f"{left_value:.4f} vs {right_value:.4f}",
        )

    # 3. Calibration selection.
    left_selection = json.loads((reference / "artifacts" / "calibration_selection.json").read_text())
    right_selection = json.loads((candidate / "artifacts" / "calibration_selection.json").read_text())
    check(
        "calibration method",
        left_selection["selected_method"] == right_selection["selected_method"],
        f"{left_selection['selected_method']} vs {right_selection['selected_method']}",
    )
    left_metrics = {row["method"]: row for row in left_selection["metrics_by_method"]}
    right_metrics = {row["method"]: row for row in right_selection["metrics_by_method"]}
    for method in left_metrics:
        for key, tolerance in [
            ("brier_mean", TOLERANCES["brier_abs"]),
            ("roc_auc_mean", TOLERANCES["roc_auc_abs"]),
            ("ap_mean", TOLERANCES["average_precision_abs"]),
        ]:
            left_value = left_metrics[method][key]
            right_value = right_metrics[method][key]
            check(
                f"calibration {method} {key}",
                abs(left_value - right_value) <= tolerance,
                f"{left_value:.4f} vs {right_value:.4f}",
            )

    # 4. Threshold configuration and OOF metrics.
    left_threshold = json.loads((reference / "artifacts" / "decision_threshold.json").read_text())
    right_threshold = json.loads((candidate / "artifacts" / "decision_threshold.json").read_text())
    check(
        "decision threshold",
        abs(left_threshold["decision_threshold"] - right_threshold["decision_threshold"])
        <= TOLERANCES["threshold_abs"],
        f"{left_threshold['decision_threshold']:.2f} vs {right_threshold['decision_threshold']:.2f}",
    )
    check(
        "threshold model pairing",
        left_threshold["model_artifact"] == right_threshold["model_artifact"],
        left_threshold["model_artifact"],
    )
    for key in ["brier", "ece"]:
        left_value = left_threshold["oof_metrics"]["calibrated"][key]
        right_value = right_threshold["oof_metrics"]["calibrated"][key]
        tolerance = TOLERANCES["brier_abs"] if key == "brier" else TOLERANCES["ece_abs"]
        check(f"OOF {key}", abs(left_value - right_value) <= tolerance, f"{left_value:.4f} vs {right_value:.4f}")

    # 5. Final evaluation metrics.
    left_eval = json.loads((reference / "artifacts" / "evaluation_metrics.json").read_text())
    right_eval = json.loads((candidate / "artifacts" / "evaluation_metrics.json").read_text())
    for key, tolerance in [
        ("roc_auc", TOLERANCES["roc_auc_abs"]),
        ("pr_auc", TOLERANCES["average_precision_abs"]),
        ("brier", TOLERANCES["brier_abs"]),
        ("ece", TOLERANCES["ece_abs"]),
    ]:
        left_value = left_eval["calibrated"][key]
        right_value = right_eval["calibrated"][key]
        check(f"test {key}", abs(left_value - right_value) <= tolerance, f"{left_value:.4f} vs {right_value:.4f}")

    # 6. Served pipeline predictions.
    left_pipeline = joblib.load(reference / "artifacts" / "selected_inference_pipeline.joblib")
    right_pipeline = joblib.load(candidate / "artifacts" / "selected_inference_pipeline.joblib")
    sample = pd.read_csv(reference / "data" / "processed" / "splits" / "test.csv").head(200).drop(columns="Churn")
    max_probability_diff = float(
        np.abs(
            left_pipeline.predict_proba(sample)[:, 1]
            - right_pipeline.predict_proba(sample)[:, 1]
        ).max()
    )
    check(
        "served pipeline predictions",
        max_probability_diff <= TOLERANCES["served_probability_max_abs"],
        f"max abs diff {max_probability_diff:.2e}",
    )

    # 7. SHAP importance.
    left_shap = pd.read_csv(reference / "artifacts" / "shap_global_importance.csv", index_col=0)["mean_abs_shap"]
    right_shap = pd.read_csv(candidate / "artifacts" / "shap_global_importance.csv", index_col=0)["mean_abs_shap"]
    relative = ((left_shap - right_shap.reindex(left_shap.index)).abs() / left_shap.clip(lower=1e-9)).max()
    check(
        "SHAP grouped importance",
        relative <= TOLERANCES["shap_relative"],
        f"max relative diff {relative:.2%}",
    )

    print()
    if failures:
        print(f"Reproducibility check FAILED: {len(failures)} comparison(s) out of tolerance: {failures}")
        return 1
    print("Reproducibility check passed: all artifacts within tolerance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
