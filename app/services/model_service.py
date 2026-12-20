from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

import joblib
import pandas as pd

from app.core.contracts import (
    ContractError,
    ensure_threshold_matches_model,
    load_threshold_config,
)
from app.core.errors import ModelNotReadyError

logger = logging.getLogger(__name__)

PROBABILITY_INDEX = 1


@dataclass(frozen=True)
class PredictionResult:
    churn_probability: float
    churn_prediction: bool
    decision_threshold: float


class ModelService:
    """Loads the fitted pipeline once and serves churn probabilities.

    Preprocessing is part of the persisted scikit-learn pipeline, so the
    service never re-implements encoders or scalers. This is what prevents
    training-serving skew.
    """

    def __init__(
        self,
        model_path: Path,
        decision_threshold: float | None = None,
    ) -> None:
        self._lock = Lock()
        self._pipeline = self._load(model_path)
        self._feature_names = list(self._pipeline.feature_names_in_)
        self._decision_threshold = (
            decision_threshold
            if decision_threshold is not None
            else self._load_threshold(model_path)
        )

    @staticmethod
    def _load_threshold(model_path: Path) -> float:
        """Read the optimized threshold from the artifact bundle, if present."""
        threshold_path = model_path.parent / "decision_threshold.json"
        if not threshold_path.exists():
            logger.warning(
                "decision_threshold_artifact_missing",
                extra={"path": str(threshold_path), "fallback": 0.5},
            )
            return 0.5

        try:
            config = load_threshold_config(threshold_path)
            ensure_threshold_matches_model(config, model_path)
        except ContractError as exc:
            raise ModelNotReadyError(str(exc)) from exc

        return config.decision_threshold

    @staticmethod
    def _load(model_path: Path):
        if not model_path.exists():
            raise ModelNotReadyError(f"Model artifact not found: {model_path}")

        pipeline = joblib.load(model_path)

        if not hasattr(pipeline, "predict_proba"):
            raise ModelNotReadyError(
                "The loaded artifact is not a classifier with predict_proba()."
            )
        if not hasattr(pipeline, "feature_names_in_"):
            raise ModelNotReadyError(
                "The loaded artifact does not expose feature_names_in_; "
                "it must be a fitted pipeline."
            )
        return pipeline

    @property
    def feature_names(self) -> list[str]:
        return list(self._feature_names)

    @property
    def default_threshold(self) -> float:
        return self._decision_threshold

    def predict(
        self,
        features: dict[str, object],
        decision_threshold: float | None = None,
    ) -> PredictionResult:
        threshold = (
            self._decision_threshold
            if decision_threshold is None
            else decision_threshold
        )

        missing = set(self._feature_names) - set(features)
        if missing:
            raise ValueError(f"Missing features: {sorted(missing)}")

        frame = pd.DataFrame(
            [{name: features[name] for name in self._feature_names}]
        )

        # LightGBM and scikit-learn estimators are read-only during
        # prediction; the lock keeps the API predictable if a model is ever
        # swapped at runtime.
        with self._lock:
            probability = float(self._pipeline.predict_proba(frame)[0, PROBABILITY_INDEX])

        return PredictionResult(
            churn_probability=probability,
            churn_prediction=probability >= threshold,
            decision_threshold=threshold,
        )
