from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class YesNo(str, Enum):
    YES = "Yes"
    NO = "No"


class YesNoNoPhoneService(str, Enum):
    YES = "Yes"
    NO = "No"
    NO_PHONE_SERVICE = "No phone service"


class YesNoNoInternetService(str, Enum):
    YES = "Yes"
    NO = "No"
    NO_INTERNET_SERVICE = "No internet service"


class CustomerFeatures(BaseModel):
    """Raw customer attributes accepted by the trained pipeline.

    Field names and allowed values mirror the training dataset exactly.
    The pipeline owns every preprocessing step, so requests must contain
    the raw values (not encoded ones).
    """

    model_config = ConfigDict(extra="forbid")

    gender: Literal["Male", "Female"]
    SeniorCitizen: Literal[0, 1]
    Partner: YesNo
    Dependents: YesNo
    tenure: int = Field(ge=0, le=100)
    PhoneService: YesNo
    MultipleLines: YesNoNoPhoneService
    InternetService: Literal["No", "DSL", "Fiber optic"]
    OnlineSecurity: YesNoNoInternetService
    OnlineBackup: YesNoNoInternetService
    DeviceProtection: YesNoNoInternetService
    TechSupport: YesNoNoInternetService
    StreamingTV: YesNoNoInternetService
    StreamingMovies: YesNoNoInternetService
    Contract: Literal["Two year", "One year", "Month-to-month"]
    PaperlessBilling: YesNo
    PaymentMethod: Literal[
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ]
    MonthlyCharges: float = Field(ge=0, allow_inf_nan=False)
    TotalCharges: float = Field(ge=0, allow_inf_nan=False)


class PredictionRequest(CustomerFeatures):
    """Customer features plus an optional per-request threshold override."""

    decision_threshold: float | None = Field(
        default=None, ge=0.0, le=1.0, allow_inf_nan=False
    )


class PredictionResponse(BaseModel):
    request_id: str
    churn_probability: float = Field(ge=0.0, le=1.0)
    churn_prediction: bool
    decision_threshold: float = Field(ge=0.0, le=1.0)
    model_version: str


class HealthResponse(BaseModel):
    status: str
    version: str
    model_loaded: bool


class ReadinessResponse(BaseModel):
    status: str
    model_loaded: bool
    model_version: str
