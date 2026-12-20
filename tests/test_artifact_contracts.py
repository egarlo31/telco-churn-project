"""Contract tests for the versioned artifact bundle."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.contracts import (
    SCHEMA_VERSION,
    ContractError,
    ensure_threshold_matches_model,
    load_calibration_selection,
    load_evaluation_metrics,
    load_model_metadata,
    load_threshold_config,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = PROJECT_ROOT / "artifacts"
THRESHOLD_PATH = ARTIFACTS / "decision_threshold.json"
MODEL_PATH = ARTIFACTS / "selected_inference_pipeline.joblib"


def _threshold_payload() -> dict:
    return json.loads(THRESHOLD_PATH.read_text())


def test_real_artifacts_satisfy_their_contracts():
    threshold = load_threshold_config(THRESHOLD_PATH)
    metadata = load_model_metadata(ARTIFACTS / "model_metadata.json")
    metrics = load_evaluation_metrics(ARTIFACTS / "evaluation_metrics.json")
    selection = load_calibration_selection(ARTIFACTS / "calibration_selection.json")

    assert threshold.schema_version == SCHEMA_VERSION
    ensure_threshold_matches_model(threshold, MODEL_PATH)

    # Cross-artifact consistency.
    assert metadata.calibration_method == threshold.calibration_method
    assert metadata.decision_threshold == pytest.approx(threshold.decision_threshold)
    assert metrics.calibration_method == threshold.calibration_method
    assert metrics.decision_threshold == pytest.approx(threshold.decision_threshold)
    assert selection.selected_method == threshold.calibration_method
    assert selection.test_data_used is False


def test_threshold_must_match_the_loaded_model():
    threshold = load_threshold_config(THRESHOLD_PATH)
    mismatched = threshold.model_copy(update={"model_artifact": "other-model.joblib"})

    with pytest.raises(ContractError, match="belongs to"):
        ensure_threshold_matches_model(mismatched, MODEL_PATH)


def test_unsupported_schema_version_is_rejected(tmp_path):
    payload = _threshold_payload()
    payload["schema_version"] = 99
    path = tmp_path / "threshold.json"
    path.write_text(json.dumps(payload))

    with pytest.raises(ContractError, match="schema_version"):
        load_threshold_config(path)


def test_missing_required_field_is_rejected(tmp_path):
    payload = _threshold_payload()
    del payload["decision_threshold"]
    path = tmp_path / "threshold.json"
    path.write_text(json.dumps(payload))

    with pytest.raises(ContractError, match="decision_threshold"):
        load_threshold_config(path)


def test_malformed_json_is_rejected(tmp_path):
    path = tmp_path / "threshold.json"
    path.write_text("{not json")

    with pytest.raises(ContractError, match="not valid JSON"):
        load_threshold_config(path)


def test_missing_artifact_is_rejected(tmp_path):
    with pytest.raises(ContractError, match="not found"):
        load_threshold_config(tmp_path / "absent.json")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("decision_threshold", 0.0),
        ("decision_threshold", 1.0),
        ("cost_false_positive", -1),
        ("cost_false_negative", -1),
        ("model_artifact", ""),
    ],
)
def test_out_of_range_threshold_values_are_rejected(tmp_path, field, value):
    payload = _threshold_payload()
    payload[field] = value
    path = tmp_path / "threshold.json"
    path.write_text(json.dumps(payload))

    with pytest.raises(ContractError):
        load_threshold_config(path)
