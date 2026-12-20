from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the inference service.

    Every value can be overridden with an environment variable of the same
    name (upper-cased), which keeps the container configuration explicit.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "telco-churn-inference"
    app_version: str = "1.0.0"
    model_path: Path = Path("artifacts/selected_inference_pipeline.joblib")
    model_version: str = "lightgbm-sigmoid-calibrated-v1"
    # When unset, the service reads artifacts/decision_threshold.json next to
    # the model. An explicit value always wins.
    decision_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
