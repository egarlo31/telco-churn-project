"""Independent ML audit.

These tests recompute the reported numbers from the persisted artifacts and
splits. They never write to artifacts/, data/ or notebooks/.
"""

from __future__ import annotations

import ast
import hashlib
import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import shap
import sklearn
import lightgbm
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
TRAIN_PATH = PROJECT_ROOT / "data" / "processed" / "splits" / "train.csv"
TEST_PATH = PROJECT_ROOT / "data" / "processed" / "splits" / "test.csv"
TUNING_PATH = PROJECT_ROOT / "data" / "processed" / "tuning_summary.csv"
ARTIFACTS = PROJECT_ROOT / "artifacts"
MODEL_PATH = ARTIFACTS / "selected_lightgbm_pipeline.joblib"
PREPROCESSOR_PATH = ARTIFACTS / "preprocessor.joblib"
THRESHOLD_PATH = ARTIFACTS / "decision_threshold.json"
METRICS_PATH = ARTIFACTS / "evaluation_metrics.json"
METADATA_PATH = ARTIFACTS / "model_metadata.json"
OOF_PATH = ARTIFACTS / "oof_predictions.csv"
TEST_PREDICTIONS_PATH = ARTIFACTS / "final_test_predictions.csv"
SHAP_IMPORTANCE_PATH = ARTIFACTS / "shap_global_importance.csv"

RANDOM_STATE = 42


@pytest.fixture(scope="session")
def raw() -> pd.DataFrame:
    return pd.read_csv(RAW_PATH)


@pytest.fixture(scope="session")
def train() -> pd.DataFrame:
    return pd.read_csv(TRAIN_PATH)


@pytest.fixture(scope="session")
def test() -> pd.DataFrame:
    return pd.read_csv(TEST_PATH)


@pytest.fixture(scope="session")
def pipeline():
    model = joblib.load(MODEL_PATH)
    model.set_params(model__verbose=-1)
    return model


@pytest.fixture(scope="session")
def threshold_metadata() -> dict:
    return json.loads(THRESHOLD_PATH.read_text())


@pytest.fixture(scope="session")
def metrics() -> dict:
    return json.loads(METRICS_PATH.read_text())


# ---------------------------------------------------------------------------
# Dataset integrity and split separation
# ---------------------------------------------------------------------------

def test_raw_dataset_integrity(raw):
    assert raw.shape == (7043, 21)
    assert raw["customerID"].is_unique
    assert not raw.duplicated().any()
    assert raw["Churn"].value_counts().to_dict() == {"No": 5174, "Yes": 1869}

    total_charges = pd.to_numeric(raw["TotalCharges"], errors="coerce")
    assert total_charges.isna().sum() == 11
    # All blank charges belong to brand-new customers.
    assert set(raw.loc[total_charges.isna(), "tenure"]) == {0}


def test_split_is_reproducible_and_customers_are_disjoint(raw, train, test):
    raw = raw.copy()
    raw["TotalCharges"] = pd.to_numeric(raw["TotalCharges"], errors="coerce")
    features = raw.drop(columns=["Churn", "customerID"])
    target = raw["Churn"].map({"Yes": 1, "No": 0})

    x_train, x_test, y_train, y_test, ids_train, ids_test = train_test_split(
        features,
        target,
        raw["customerID"],
        test_size=0.2,
        random_state=RANDOM_STATE,
        stratify=target,
    )

    expected_train = x_train.reset_index(drop=True).copy()
    expected_train["Churn"] = y_train.reset_index(drop=True)
    expected_test = x_test.reset_index(drop=True).copy()
    expected_test["Churn"] = y_test.reset_index(drop=True)

    assert train.equals(expected_train)
    assert test.equals(expected_test)
    assert set(ids_train).isdisjoint(ids_test)
    assert len(set(ids_train) | set(ids_test)) == 7043
    assert len(train) + len(test) == 7043


def test_target_is_not_a_feature(train, test):
    assert "Churn" in train.columns and "Churn" in test.columns
    assert "customerID" not in train.columns
    assert "customerID" not in test.columns
    assert set(train["Churn"].unique()) <= {0, 1}
    assert set(test["Churn"].unique()) <= {0, 1}


def test_preprocessor_was_fitted_on_training_data_only(train, test, pipeline):
    preprocessor = joblib.load(PREPROCESSOR_PATH)
    pipeline_preprocessor = pipeline.named_steps["preprocessor"]

    # The standalone artifact and the one embedded in the pipeline agree.
    np.testing.assert_allclose(
        preprocessor.transform(train.drop(columns="Churn")),
        pipeline_preprocessor.transform(train.drop(columns="Churn")),
    )

    scaler = (
        preprocessor.named_transformers_["numerical_pipeline"]
        .named_steps["scaler"]
    )
    imputer = (
        preprocessor.named_transformers_["numerical_pipeline"]
        .named_steps["imputer"]
    )

    numeric = train[["tenure", "MonthlyCharges", "TotalCharges"]]
    imputed_train = pd.DataFrame(
        imputer.transform(numeric), columns=numeric.columns
    )
    np.testing.assert_allclose(scaler.mean_, imputed_train.mean().to_numpy())

    # If the scaler had seen the test set, its means would differ measurably.
    full = pd.concat(
        [train.drop(columns="Churn"), test.drop(columns="Churn")]
    )[["tenure", "MonthlyCharges", "TotalCharges"]]
    full_imputed = pd.DataFrame(imputer.transform(full), columns=full.columns)
    assert np.abs(scaler.mean_ - full_imputed.mean().to_numpy()).max() > 1e-3

    encoder = (
        preprocessor.named_transformers_["categorical_pipeline"]
        .named_steps["onehot"]
    )
    for column, categories in zip(encoder.feature_names_in_, encoder.categories_):
        assert set(categories) <= set(train[column].dropna().unique())


# ---------------------------------------------------------------------------
# OOF generation, threshold optimization and final evaluation
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def reproduced_oof(train, pipeline):
    x = train.drop(columns="Churn")
    y = train["Churn"]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    probabilities = cross_val_predict(
        pipeline, x, y, cv=cv, method="predict_proba", n_jobs=-1
    )[:, 1]
    return y.to_numpy(), probabilities


def test_oof_probabilities_are_reproducible(reproduced_oof):
    y, probabilities = reproduced_oof
    saved = pd.read_csv(OOF_PATH)

    assert len(saved) == len(y)
    np.testing.assert_allclose(saved["y_prob"].to_numpy(), probabilities, atol=1e-12)
    assert np.array_equal(saved["y_true"].to_numpy(), y)

    assert roc_auc_score(y, probabilities) == pytest.approx(0.8479455962170752)
    assert average_precision_score(y, probabilities) == pytest.approx(0.6637313166841452)


def test_threshold_optimization_is_reproducible(reproduced_oof, threshold_metadata):
    y, probabilities = reproduced_oof
    thresholds = np.round(np.arange(0.01, 1.00, 0.01), 2)

    rows = []
    for threshold in thresholds:
        predicted = (probabilities >= threshold).astype(int)
        tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
        rows.append(
            {
                "threshold": threshold,
                "false_positive": fp,
                "false_negative": fn,
                "f1": f1_score(y, predicted, zero_division=0),
            }
        )
    sweep = pd.DataFrame(rows)

    f1_optimal = float(sweep.loc[sweep["f1"].idxmax(), "threshold"])

    cost_fp = threshold_metadata["cost_false_positive"]
    cost_fn = threshold_metadata["cost_false_negative"]
    sweep["cost"] = (
        sweep["false_positive"] * cost_fp + sweep["false_negative"] * cost_fn
    ) / len(y)
    minimum = sweep["cost"].min()
    plateau = sweep[sweep["cost"] <= minimum * 1.01]
    cost_optimal = float(plateau.sort_values("f1", ascending=False).iloc[0]["threshold"])

    assert f1_optimal == pytest.approx(threshold_metadata["f1_optimal_threshold"])
    assert cost_optimal == pytest.approx(threshold_metadata["decision_threshold"])
    assert threshold_metadata["costs_are_hypothetical"] is True

    # The documented plateau tie-break means the exported threshold is not
    # necessarily the exact cost minimum.
    exact_minimum = float(sweep.loc[sweep["cost"].idxmin(), "threshold"])
    assert exact_minimum == pytest.approx(0.38)
    assert cost_optimal == pytest.approx(0.39)


def test_threshold_notebook_never_loads_test_data():
    notebook = json.loads(
        (PROJECT_ROOT / "notebooks" / "07_threshold_optimization.ipynb").read_text()
    )
    code = "\n".join(
        "".join(cell["source"])
        for cell in notebook["cells"]
        if cell["cell_type"] == "code"
    )
    assert "splits/test.csv" not in code
    assert "test_data" not in code


def test_final_test_metrics_are_reproducible(test, pipeline, metrics):
    x = test.drop(columns="Churn")
    y = test["Churn"].to_numpy()
    probabilities = pipeline.predict_proba(x)[:, 1]

    saved = pd.read_csv(TEST_PREDICTIONS_PATH)
    np.testing.assert_allclose(saved["y_prob"].to_numpy(), probabilities, atol=1e-12)

    assert roc_auc_score(y, probabilities) == pytest.approx(metrics["roc_auc"])
    assert average_precision_score(y, probabilities) == pytest.approx(metrics["pr_auc"])
    assert brier_score_loss(y, probabilities) == pytest.approx(metrics["brier_score"])

    for threshold_key, threshold in [
        ("threshold_0.5", 0.5),
        (f"threshold_{metrics['decision_threshold']:.2f}", metrics["decision_threshold"]),
    ]:
        predicted = (probabilities >= threshold).astype(int)
        saved_metrics = metrics["metrics_at_thresholds"][threshold_key]
        assert precision_score(y, predicted) == pytest.approx(saved_metrics["precision"])
        assert recall_score(y, predicted) == pytest.approx(saved_metrics["recall"])
        assert f1_score(y, predicted) == pytest.approx(saved_metrics["f1"])


def test_bootstrap_confidence_intervals_are_reproducible(test, pipeline, metrics):
    x = test.drop(columns="Churn")
    y = test["Churn"].to_numpy()
    probabilities = pipeline.predict_proba(x)[:, 1]
    threshold = metrics["decision_threshold"]

    rng = np.random.default_rng(RANDOM_STATE)
    samples = {"roc_auc": [], "pr_auc": [], "f1_optimized": [], "f1_default": []}
    for _ in range(1000):
        indices = rng.integers(0, len(y), len(y))
        sample_y = y[indices]
        if len(np.unique(sample_y)) < 2:
            continue
        sample_probability = probabilities[indices]
        samples["roc_auc"].append(roc_auc_score(sample_y, sample_probability))
        samples["pr_auc"].append(average_precision_score(sample_y, sample_probability))
        samples["f1_optimized"].append(
            f1_score(sample_y, (sample_probability >= threshold).astype(int))
        )
        samples["f1_default"].append(
            f1_score(sample_y, (sample_probability >= 0.5).astype(int))
        )

    for name, values in samples.items():
        assert np.percentile(values, 2.5) == pytest.approx(
            metrics["bootstrap_95ci"]["ci_2.5%"][name], abs=1e-9
        )
        assert np.percentile(values, 97.5) == pytest.approx(
            metrics["bootstrap_95ci"]["ci_97.5%"][name], abs=1e-9
        )


# ---------------------------------------------------------------------------
# LightGBM vs Logistic Regression, SHAP, calibration, artifacts
# ---------------------------------------------------------------------------

def test_lightgbm_advantage_over_logistic_regression_is_marginal(
    train, pipeline, reproduced_oof
):
    x = train.drop(columns="Churn")
    y = train["Churn"]

    tuning = pd.read_csv(TUNING_PATH)
    lr_row = tuning.loc[tuning["model"] == "logistic_regression"].iloc[0]
    params = {
        key.removeprefix("model__"): value
        for key, value in ast.literal_eval(lr_row["best_params"]).items()
    }
    params["max_iter"] = 5000

    logistic = Pipeline(
        [
            ("preprocessor", clone(pipeline.named_steps["preprocessor"])),
            ("model", LogisticRegression(**params)),
        ]
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    lr_probabilities = cross_val_predict(
        logistic, x, y, cv=cv, method="predict_proba", n_jobs=-1
    )[:, 1]

    y_oof, lgb_probabilities = reproduced_oof

    # Threaded BLAS can introduce ~1e-7 run-to-run differences in the
    # iterative LR solver, so compare with a small absolute tolerance.
    assert roc_auc_score(y_oof, lr_probabilities) == pytest.approx(
        0.8453684303238386, abs=1e-5
    )
    assert average_precision_score(y_oof, lr_probabilities) == pytest.approx(
        0.6568519124850403, abs=1e-5
    )

    delta_auc = roc_auc_score(y_oof, lgb_probabilities) - roc_auc_score(
        y_oof, lr_probabilities
    )
    delta_ap = average_precision_score(y_oof, lgb_probabilities) - average_precision_score(
        y_oof, lr_probabilities
    )

    # The claimed advantage is tiny; it is not a meaningful improvement.
    assert 0 < delta_auc < 0.01
    assert 0 < delta_ap < 0.01


def test_shap_values_are_additive_and_importance_matches_export(test, pipeline):
    x = test.drop(columns="Churn")
    preprocessor = pipeline.named_steps["preprocessor"]
    model = pipeline.named_steps["model"]

    transformed = preprocessor.transform(x)
    feature_names = list(preprocessor.get_feature_names_out())
    explainer = shap.TreeExplainer(model)
    shap_values = np.asarray(explainer.shap_values(transformed))

    margins = model.predict(transformed, raw_score=True)
    reconstructed = float(np.ravel(explainer.expected_value)[0]) + shap_values.sum(axis=1)
    np.testing.assert_allclose(margins, reconstructed, atol=1e-9)

    probabilities = model.predict_proba(transformed)[:, 1]
    np.testing.assert_allclose(1 / (1 + np.exp(-reconstructed)), probabilities, atol=1e-9)

    def original_feature(encoded_name: str) -> str:
        base = encoded_name.split("__", 1)[1]
        for column in x.columns:
            if base == column or base.startswith(column + "_"):
                return column
        return base

    grouped = pd.Series(
        [original_feature(name) for name in feature_names], index=feature_names
    )
    importance = (
        pd.DataFrame(shap_values, columns=feature_names)
        .T.groupby(grouped).sum().T.abs().mean()
    )
    saved = pd.read_csv(SHAP_IMPORTANCE_PATH, index_col=0)["mean_abs_shap"]

    pd.testing.assert_series_equal(
        importance.sort_index(), saved.sort_index(), check_names=False, rtol=1e-12
    )


def test_probabilities_are_not_calibrated(test, pipeline):
    """Characterises a known weakness: class weights inflate probabilities."""
    x = test.drop(columns="Churn")
    y = test["Churn"].to_numpy()
    probabilities = pipeline.predict_proba(x)[:, 1]

    bins = pd.qcut(pd.Series(probabilities), 10, labels=False, duplicates="drop")
    frame = pd.DataFrame({"p": probabilities, "y": y, "bin": bins})
    ece = sum(
        len(group) / len(frame) * abs(group["p"].mean() - group["y"].mean())
        for _, group in frame.groupby("bin")
    )

    # Deliberately asserts the defect so it cannot silently disappear.
    assert ece > 0.10
    assert probabilities.mean() > y.mean() + 0.10


def test_artifact_hashes_and_versions_are_consistent():
    metadata = json.loads(METADATA_PATH.read_text())
    files = {
        "model": MODEL_PATH,
        "threshold": THRESHOLD_PATH,
        "train_split": TRAIN_PATH,
        "test_split": TEST_PATH,
    }
    for key, path in files.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == metadata["sha256"][key]

    assert metadata["versions"] == {
        "python": platform.python_version(),
        "scikit-learn": sklearn.__version__,
        "lightgbm": lightgbm.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
