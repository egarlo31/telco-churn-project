"""Active ML quality gates.

These are *regression alarms*, not model-selection criteria. They must never be
tuned using the final test set: every statistic here comes from the persisted
out-of-fold (OOF) predictions on the training split, from the training split
itself, or from the serialized artifacts.

Acceptance criteria rationale
-----------------------------
The baseline is the accepted calibrated LightGBM (v1.0.0). For each metric a
95% bootstrap interval was computed on the OOF predictions. A gate is placed at
or just beyond the corresponding interval bound, which means:

- a model that passes is statistically indistinguishable from the baseline at
  a documented degradation budget;
- a model that fails is outside the sampling noise of the accepted model, so
  the alarm is meaningful rather than triggered by ordinary fold variation.

| Metric | Baseline | 95% CI | Gate | Headroom |
|---|---|---|---|---|
| ROC-AUC | 0.8483 | [0.8379, 0.8584] | >= 0.83 | -2.2% relative |
| Average precision | 0.6641 | [0.6379, 0.6905] | >= 0.63 | -5.1% relative |
| Brier | 0.1339 | [0.1290, 0.1391] | <= 0.15 | +12% relative |
| Log loss | 0.4122 | [0.3993, 0.4258] | <= 0.45 | +9.2% relative |
| ECE (15 bins) | 0.0152 | [0.0147, 0.0291] | <= 0.05 | 3.3x baseline |

ROC-AUC and average precision protect ranking quality (average precision is
the primary imbalance-aware summary). Brier and log loss are proper scoring
rules that jointly protect calibration and sharpness. ECE is a slow,
human-interpretable alarm and is deliberately given a loose band: it is a
binned statistic with high variance and is not used for selection.

Floating-point comparisons use tolerances (never exact equality) because BLAS
and LightGBM reductions can differ across hardware.
"""

from __future__ import annotations

import hashlib
import json
import platform
import re
from pathlib import Path

import joblib
import lightgbm
import numpy as np
import pandas as pd
import pytest
import sklearn
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

from app.core.contracts import (
    SCHEMA_VERSION,
    ensure_threshold_matches_model,
    load_calibration_selection,
    load_evaluation_metrics,
    load_model_metadata,
    load_threshold_config,
)
from app.core.version_compat import is_python_version_compatible
from app.services.model_service import ModelService

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = PROJECT_ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
TRAIN_PATH = PROJECT_ROOT / "data" / "processed" / "splits" / "train.csv"
TEST_PATH = PROJECT_ROOT / "data" / "processed" / "splits" / "test.csv"
ARTIFACTS = PROJECT_ROOT / "artifacts"
RAW_MODEL_PATH = ARTIFACTS / "selected_lightgbm_pipeline.joblib"
SERVED_MODEL_PATH = ARTIFACTS / "selected_inference_pipeline.joblib"
THRESHOLD_PATH = ARTIFACTS / "decision_threshold.json"
SELECTION_PATH = ARTIFACTS / "calibration_selection.json"
METRICS_PATH = ARTIFACTS / "evaluation_metrics.json"
METADATA_PATH = ARTIFACTS / "model_metadata.json"
OOF_PATH = ARTIFACTS / "oof_predictions.csv"
CALIBRATED_OOF_PATH = ARTIFACTS / "calibrated_oof_predictions.csv"
REFERENCE_PATH = Path(__file__).parent / "fixtures" / "prediction_reference.json"

RANDOM_STATE = 42

EXPECTED_RAW_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
    "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
    "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod",
    "MonthlyCharges", "TotalCharges", "Churn",
]

EXPECTED_FEATURES = [column for column in EXPECTED_RAW_COLUMNS if column not in {"customerID", "Churn"}]

GATES = {
    "roc_auc": {"minimum": 0.83, "baseline": 0.8483, "ci": (0.8379, 0.8584)},
    "average_precision": {"minimum": 0.63, "baseline": 0.6641, "ci": (0.6379, 0.6905)},
    "brier": {"maximum": 0.15, "baseline": 0.1339, "ci": (0.1290, 0.1391)},
    "log_loss": {"maximum": 0.45, "baseline": 0.4122, "ci": (0.3993, 0.4258)},
    "ece": {"maximum": 0.05, "baseline": 0.0152, "ci": (0.0147, 0.0291)},
}


def expected_calibration_error(probabilities, y_true, n_bins: int = 15) -> float:
    bins = pd.qcut(pd.Series(probabilities), q=n_bins, labels=False, duplicates="drop")
    frame = pd.DataFrame({"p": probabilities, "y": y_true, "bin": bins})
    return float(
        sum(
            len(group) / len(frame) * abs(group.p.mean() - group.y.mean())
            for _, group in frame.groupby("bin")
        )
    )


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
def raw_pipeline():
    pipeline = joblib.load(RAW_MODEL_PATH)
    pipeline.set_params(model__verbose=-1)
    return pipeline


@pytest.fixture(scope="session")
def served_pipeline():
    return joblib.load(SERVED_MODEL_PATH)


@pytest.fixture(scope="session")
def calibrated_oof() -> pd.DataFrame:
    return pd.read_csv(CALIBRATED_OOF_PATH)


@pytest.fixture(scope="session")
def oof_metrics(calibrated_oof) -> dict:
    y = calibrated_oof["y_true"].to_numpy()
    p = calibrated_oof["y_prob_calibrated"].to_numpy()
    return {
        "roc_auc": roc_auc_score(y, p),
        "average_precision": average_precision_score(y, p),
        "brier": brier_score_loss(y, p),
        "log_loss": log_loss(y, p),
        "ece": expected_calibration_error(p, y),
        "mean_probability": float(p.mean()),
        "observed_rate": float(y.mean()),
    }


# ---------------------------------------------------------------------------
# Dataset, split and leakage
# ---------------------------------------------------------------------------

def test_dataset_schema_consistency(raw):
    assert raw.columns.tolist() == EXPECTED_RAW_COLUMNS
    assert raw.shape == (7043, 21)
    assert raw["customerID"].is_unique
    assert not raw.duplicated().any()
    assert set(raw["Churn"].unique()) == {"Yes", "No"}

    numeric_total_charges = pd.to_numeric(raw["TotalCharges"], errors="coerce")
    assert numeric_total_charges.isna().sum() == 11
    assert set(raw.loc[numeric_total_charges.isna(), "tenure"]) == {0}


def test_train_test_separation(raw, train, test):
    raw = raw.copy()
    raw["TotalCharges"] = pd.to_numeric(raw["TotalCharges"], errors="coerce")
    features = raw.drop(columns=["Churn", "customerID"])
    target = raw["Churn"].map({"Yes": 1, "No": 0})

    x_train, x_test, y_train, y_test, ids_train, ids_test = train_test_split(
        features, target, raw["customerID"],
        test_size=0.2, random_state=RANDOM_STATE, stratify=target,
    )

    expected_train = x_train.reset_index(drop=True).copy()
    expected_train["Churn"] = y_train.reset_index(drop=True)
    expected_test = x_test.reset_index(drop=True).copy()
    expected_test["Churn"] = y_test.reset_index(drop=True)

    assert train.equals(expected_train)
    assert test.equals(expected_test)
    assert set(ids_train).isdisjoint(ids_test)
    assert len(set(ids_train) | set(ids_test)) == 7043
    assert train.columns.tolist() == EXPECTED_FEATURES + ["Churn"]


def test_no_data_leakage(train, test, raw_pipeline):
    assert "customerID" not in train.columns
    assert "Churn" not in raw_pipeline.feature_names_in_

    preprocessor = raw_pipeline.named_steps["preprocessor"]
    scaler = preprocessor.named_transformers_["numerical_pipeline"].named_steps["scaler"]
    imputer = preprocessor.named_transformers_["numerical_pipeline"].named_steps["imputer"]

    numeric_columns = ["tenure", "MonthlyCharges", "TotalCharges"]
    imputed_train = pd.DataFrame(
        imputer.transform(train[numeric_columns]), columns=numeric_columns
    )
    np.testing.assert_allclose(scaler.mean_, imputed_train.mean().to_numpy(), atol=1e-12)

    full = pd.concat([train.drop(columns="Churn"), test.drop(columns="Churn")])[numeric_columns]
    imputed_full = pd.DataFrame(imputer.transform(full), columns=numeric_columns)
    assert np.abs(scaler.mean_ - imputed_full.mean().to_numpy()).max() > 1e-3

    encoder = preprocessor.named_transformers_["categorical_pipeline"].named_steps["onehot"]
    for column, categories in zip(encoder.feature_names_in_, encoder.categories_):
        assert set(categories) <= set(train[column].dropna().unique())

    selection = load_calibration_selection(SELECTION_PATH)
    assert selection.test_data_used is False

    for notebook_name in ["07_threshold_optimization", "10_calibration_analysis"]:
        notebook = json.loads((PROJECT_ROOT / "notebooks" / f"{notebook_name}.ipynb").read_text())
        code = "\n".join(
            "".join(cell["source"])
            for cell in notebook["cells"]
            if cell["cell_type"] == "code"
        )
        assert "read_csv(TEST" not in code
        assert '"splits" / "test.csv"' not in code


# ---------------------------------------------------------------------------
# Seeds and CV reproducibility
# ---------------------------------------------------------------------------

STOCHASTIC_ESTIMATORS = [
    "ExtraTreesClassifier", "GradientBoostingClassifier",
    "HistGradientBoostingClassifier", "MLPClassifier", "XGBClassifier",
    "LGBMClassifier", "CatBoostClassifier", "RandomForestClassifier",
    "DecisionTreeClassifier", "LogisticRegression", "SVC",
]


def test_notebook_estimators_and_cv_splits_are_seeded():
    for notebook_name in [
        "04_baseline_models",
        "05_model_comparison",
        "06_hyperparameter_tuning",
    ]:
        notebook = json.loads((PROJECT_ROOT / "notebooks" / f"{notebook_name}.ipynb").read_text())
        code = "\n".join(
            "".join(cell["source"])
            for cell in notebook["cells"]
            if cell["cell_type"] == "code"
        )

        for estimator in STOCHASTIC_ESTIMATORS:
            for match in re.finditer(rf"{estimator}\(([^)]*)\)", code, flags=re.DOTALL):
                assert "random_state" in match.group(1), (
                    f"{notebook_name}: {estimator}(...) has no random_state"
                )

        for match in re.finditer(r"StratifiedKFold\(([^)]*)\)", code, flags=re.DOTALL):
            arguments = match.group(1)
            if "shuffle=True" in arguments:
                assert "random_state" in arguments, (
                    f"{notebook_name}: shuffled StratifiedKFold has no random_state"
                )


def test_served_pipeline_has_no_unseeded_random_state(served_pipeline):
    parameters = served_pipeline.get_params(deep=True)
    random_state_keys = [key for key in parameters if key.endswith("random_state")]

    assert random_state_keys
    for key in random_state_keys:
        assert parameters[key] is not None, f"{key} is not seeded"


def test_cross_validation_is_reproducible(train, raw_pipeline):
    X = train.drop(columns="Churn")
    y = train["Churn"]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

    first = cross_val_predict(raw_pipeline, X, y, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
    second = cross_val_predict(raw_pipeline, X, y, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]

    assert np.abs(first - second).max() <= 1e-12

    saved = pd.read_csv(OOF_PATH)
    assert np.abs(saved["y_prob"].to_numpy() - first).max() <= 1e-6


# ---------------------------------------------------------------------------
# Artifact integrity and compatibility
# ---------------------------------------------------------------------------

def test_model_artifact_integrity(served_pipeline):
    metadata = load_model_metadata(METADATA_PATH)

    assert hasattr(served_pipeline, "predict_proba")
    assert list(served_pipeline.feature_names_in_) == EXPECTED_FEATURES
    assert len(served_pipeline.named_steps["preprocessor"].get_feature_names_out()) == 45

    sample = pd.read_csv(TRAIN_PATH).head(3).drop(columns="Churn")
    probabilities = served_pipeline.predict_proba(sample)[:, 1]
    assert np.isfinite(probabilities).all()
    assert ((probabilities >= 0) & (probabilities <= 1)).all()

    for key, relative_path in {
        "served_model": SERVED_MODEL_PATH,
        "raw_model": RAW_MODEL_PATH,
        "threshold": THRESHOLD_PATH,
    }.items():
        digest = hashlib.sha256(relative_path.read_bytes()).hexdigest()
        assert digest == metadata.sha256[key], f"hash mismatch for {key}"

    assert metadata.versions["scikit-learn"] == sklearn.__version__
    assert metadata.versions["lightgbm"] == lightgbm.__version__
    # Major.minor must match; patch releases (e.g. 3.12.13 vs 3.12.16 in CI)
    # are compatible. The exact training version stays in the metadata.
    assert is_python_version_compatible(
        metadata.versions["python"], platform.python_version()
    ), (
        f"Python {platform.python_version()} is incompatible with the training "
        f"environment {metadata.versions['python']} (major.minor must match)"
    )


def test_model_and_threshold_compatibility():
    threshold = load_threshold_config(THRESHOLD_PATH)
    selection = load_calibration_selection(SELECTION_PATH)
    metrics = load_evaluation_metrics(METRICS_PATH)

    ensure_threshold_matches_model(threshold, SERVED_MODEL_PATH)
    assert threshold.calibration_method == selection.selected_method
    assert threshold.decision_threshold == pytest.approx(metrics.decision_threshold)

    service = ModelService(SERVED_MODEL_PATH)
    assert service.default_threshold == pytest.approx(threshold.decision_threshold)


def test_prediction_regression(served_pipeline):
    reference = json.loads(REFERENCE_PATH.read_text())
    assert reference["model_artifact"] == SERVED_MODEL_PATH.name
    tolerance = reference["tolerance"]

    for case in reference["rows"]:
        frame = pd.DataFrame([case["features"]])[list(served_pipeline.feature_names_in_)]
        probability = float(served_pipeline.predict_proba(frame)[0, 1])
        assert probability == pytest.approx(case["expected_probability"], abs=tolerance)


# ---------------------------------------------------------------------------
# Calibration and performance gates
# ---------------------------------------------------------------------------

def test_probability_calibration_gate(oof_metrics):
    assert oof_metrics["ece"] <= GATES["ece"]["maximum"]
    assert oof_metrics["brier"] <= GATES["brier"]["maximum"]
    # Mean prediction must be close to the observed churn rate.
    assert abs(oof_metrics["mean_probability"] - oof_metrics["observed_rate"]) <= 0.03


def test_performance_degradation_gates(oof_metrics):
    assert oof_metrics["roc_auc"] >= GATES["roc_auc"]["minimum"]
    assert oof_metrics["average_precision"] >= GATES["average_precision"]["minimum"]
    assert oof_metrics["brier"] <= GATES["brier"]["maximum"]
    assert oof_metrics["log_loss"] <= GATES["log_loss"]["maximum"]
    assert oof_metrics["ece"] <= GATES["ece"]["maximum"]


# ---------------------------------------------------------------------------
# Training-serving consistency
# ---------------------------------------------------------------------------

def test_training_serving_consistency(train, served_pipeline):
    from app.schemas.prediction import CustomerFeatures

    service = ModelService(SERVED_MODEL_PATH)
    assert set(CustomerFeatures.model_fields) == set(served_pipeline.feature_names_in_)

    rows = train.head(3).drop(columns="Churn").to_dict(orient="records")
    for row in rows:
        features = {key: value for key, value in row.items()}
        expected = float(
            served_pipeline.predict_proba(
                pd.DataFrame([features])[list(served_pipeline.feature_names_in_)]
            )[0, 1]
        )
        result = service.predict(features)
        assert result.churn_probability == pytest.approx(expected, abs=1e-12)

        shuffled = dict(reversed(list(features.items())))
        assert service.predict(shuffled).churn_probability == pytest.approx(expected, abs=1e-12)


def test_all_artifact_contracts_are_versioned():
    for name in [
        "decision_threshold",
        "model_metadata",
        "evaluation_metrics",
        "calibration_selection",
    ]:
        payload = json.loads((ARTIFACTS / f"{name}.json").read_text())
        assert payload["schema_version"] == SCHEMA_VERSION
