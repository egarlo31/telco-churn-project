"""Lightweight contracts for the model artifact bundle.

Each JSON artifact carries an explicit ``schema_version``. The contracts are
plain Pydantic models (Pydantic is already a dependency) - no schema
management framework is introduced.

Version policy:
- ``SCHEMA_VERSION`` is incremented whenever a required field changes meaning
  or is removed.
- Readers reject unknown versions with an explicit error instead of silently
  ignoring fields.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

SCHEMA_VERSION = 1


class ContractError(RuntimeError):
    """Raised when an artifact is missing, malformed or incompatible."""


class ArtifactContract(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: int


class ThresholdConfig(ArtifactContract):
    decision_threshold: float = Field(gt=0.0, lt=1.0)
    model_artifact: str = Field(min_length=1)
    calibration_method: str = Field(min_length=1)
    cost_false_positive: float = Field(ge=0.0)
    cost_false_negative: float = Field(ge=0.0)
    costs_are_hypothetical: bool
    threshold_tie_break: str = Field(min_length=1)
    raw_cost_minimum_threshold: float = Field(gt=0.0, lt=1.0)


class ModelMetadata(ArtifactContract):
    model_version: str = Field(min_length=1)
    calibration_method: str = Field(min_length=1)
    decision_threshold: float = Field(gt=0.0, lt=1.0)
    feature_names: list[str] = Field(min_length=1)
    versions: dict[str, str]
    sha256: dict[str, str]


class EvaluationMetrics(ArtifactContract):
    served_model_artifact: str = Field(min_length=1)
    calibration_method: str = Field(min_length=1)
    decision_threshold: float = Field(gt=0.0, lt=1.0)
    calibrated: dict[str, Any]


class CalibrationSelection(ArtifactContract):
    selected_method: str = Field(min_length=1)
    test_data_used: bool
    n_train: int = Field(gt=0)
    metrics_by_method: list[dict[str, Any]] = Field(min_length=1)


def _load(path: Path, contract: type[ArtifactContract]) -> ArtifactContract:
    path = Path(path)

    try:
        payload = json.loads(path.read_text())
    except FileNotFoundError as exc:
        raise ContractError(f"Artifact not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContractError(f"Artifact is not valid JSON: {path} ({exc})") from exc

    version = payload.get("schema_version") if isinstance(payload, dict) else None
    if version != SCHEMA_VERSION:
        raise ContractError(
            f"Unsupported {contract.__name__} schema_version {version!r} in {path}; "
            f"this release supports version {SCHEMA_VERSION}."
        )

    try:
        return contract.model_validate(payload)
    except ValidationError as exc:
        raise ContractError(f"Invalid {contract.__name__} in {path}:\n{exc}") from exc


def load_threshold_config(path: Path) -> ThresholdConfig:
    return _load(path, ThresholdConfig)


def load_model_metadata(path: Path) -> ModelMetadata:
    return _load(path, ModelMetadata)


def load_evaluation_metrics(path: Path) -> EvaluationMetrics:
    return _load(path, EvaluationMetrics)


def load_calibration_selection(path: Path) -> CalibrationSelection:
    return _load(path, CalibrationSelection)


def ensure_threshold_matches_model(config: ThresholdConfig, model_path: Path) -> None:
    model_name = Path(model_path).name
    if config.model_artifact != model_name:
        raise ContractError(
            f"Threshold artifact belongs to {config.model_artifact!r}, "
            f"but the loaded model is {model_name!r}."
        )
