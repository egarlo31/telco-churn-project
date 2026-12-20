from __future__ import annotations

import json
from typing import ClassVar

import joblib
import numpy as np
import pytest

from app.core.errors import ModelNotReadyError
from app.services.model_service import ModelService

from .conftest import VALID_CUSTOMER


class _FakePipeline:
    """Deterministic stand-in used to test threshold logic in isolation."""

    feature_names_in_: ClassVar[list[str]] = ["tenure"]
    probability = 0.7

    def predict_proba(self, frame):
        return np.array([[1 - self.probability, self.probability]])


@pytest.fixture()
def fake_model_path(tmp_path, monkeypatch):
    path = tmp_path / "fake.joblib"
    path.write_bytes(b"fake")
    monkeypatch.setattr(joblib, "load", lambda _: _FakePipeline())
    return path


def test_predict_probability_and_default_threshold(fake_model_path):
    service = ModelService(fake_model_path, decision_threshold=0.6)

    result = service.predict({"tenure": 12})

    assert result.churn_probability == pytest.approx(0.7)
    assert result.churn_prediction is True
    assert result.decision_threshold == 0.6


def test_predict_respects_threshold_override(fake_model_path):
    service = ModelService(fake_model_path, decision_threshold=0.6)

    result = service.predict({"tenure": 12}, decision_threshold=0.8)

    assert result.churn_prediction is False
    assert result.decision_threshold == 0.8


def test_predict_rejects_missing_features(fake_model_path):
    service = ModelService(fake_model_path)

    with pytest.raises(ValueError, match="Missing features"):
        service.predict({})


def test_missing_artifact_raises_model_not_ready(tmp_path):
    with pytest.raises(ModelNotReadyError):
        ModelService(tmp_path / "does-not-exist.joblib")


def _threshold_payload(model_artifact: str = "model.joblib") -> dict:
    return {
        "schema_version": 1,
        "decision_threshold": 0.39,
        "model_artifact": model_artifact,
        "calibration_method": "sigmoid_lgbm",
        "cost_false_positive": 100,
        "cost_false_negative": 500,
        "costs_are_hypothetical": True,
        "threshold_tie_break": "highest F1 within 1% of the minimum cost",
        "raw_cost_minimum_threshold": 0.38,
    }


def test_threshold_is_loaded_from_artifact_bundle(tmp_path, monkeypatch):
    model_path = tmp_path / "model.joblib"
    model_path.write_bytes(b"fake")
    (tmp_path / "decision_threshold.json").write_text(json.dumps(_threshold_payload()))
    monkeypatch.setattr(joblib, "load", lambda _: _FakePipeline())

    service = ModelService(model_path)

    assert service.default_threshold == 0.39


def test_threshold_falls_back_to_half_without_bundle(tmp_path, monkeypatch):
    model_path = tmp_path / "model.joblib"
    model_path.write_bytes(b"fake")
    monkeypatch.setattr(joblib, "load", lambda _: _FakePipeline())

    service = ModelService(model_path)

    assert service.default_threshold == 0.5


def test_threshold_rejects_mismatched_model_artifact(tmp_path, monkeypatch):
    model_path = tmp_path / "model.joblib"
    model_path.write_bytes(b"fake")
    (tmp_path / "decision_threshold.json").write_text(
        json.dumps(_threshold_payload(model_artifact="another-model.joblib"))
    )
    monkeypatch.setattr(joblib, "load", lambda _: _FakePipeline())

    with pytest.raises(ModelNotReadyError, match="belongs to"):
        ModelService(model_path)


def test_repository_artifact_and_threshold_pair_loads():
    from app.core.config import Settings

    settings = Settings()
    service = ModelService(settings.model_path)

    assert 0.0 < service.default_threshold < 1.0
    assert service.default_threshold == pytest.approx(0.2)


def test_real_artifact_is_deterministic(settings):
    service = ModelService(settings.model_path, settings.decision_threshold)

    first = service.predict(VALID_CUSTOMER)
    second = service.predict(VALID_CUSTOMER)

    assert 0.0 <= first.churn_probability <= 1.0
    assert first == second
    assert service.feature_names[0] == "gender"
