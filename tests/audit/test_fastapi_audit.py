"""Independent FastAPI audit tests (in-process, no running service needed)."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.model_service import ModelService

from ..conftest import MODEL_PATH, VALID_CUSTOMER


@pytest.fixture(scope="module")
def raw_client():
    """Client that returns 500 responses instead of re-raising them."""
    settings = Settings(
        model_path=MODEL_PATH,
        decision_threshold=0.5,
        model_version="audit-model",
        log_level="CRITICAL",
    )
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        yield client


def test_probability_matches_direct_pipeline_prediction(client):
    pipeline = joblib.load(MODEL_PATH)
    frame = pd.DataFrame([VALID_CUSTOMER])[list(pipeline.feature_names_in_)]
    expected = float(pipeline.predict_proba(frame)[0, 1])

    response = client.post("/predict", json=VALID_CUSTOMER)

    assert response.status_code == 200
    assert response.json()["churn_probability"] == pytest.approx(expected)


def test_feature_order_does_not_matter(client):
    shuffled = dict(reversed(list(VALID_CUSTOMER.items())))

    first = client.post("/predict", json=VALID_CUSTOMER).json()
    second = client.post("/predict", json=shuffled).json()

    assert first["churn_probability"] == second["churn_probability"]


@pytest.mark.parametrize("threshold", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_threshold_is_applied_consistently(client, threshold):
    body = client.post(
        "/predict", json={**VALID_CUSTOMER, "decision_threshold": threshold}
    ).json()

    assert body["decision_threshold"] == threshold
    assert body["churn_prediction"] == (
        body["churn_probability"] >= threshold
    )


def test_response_schema(client):
    body = client.post("/predict", json=VALID_CUSTOMER).json()

    assert set(body) == {
        "request_id",
        "churn_probability",
        "churn_prediction",
        "decision_threshold",
        "model_version",
    }
    UUID(body["request_id"])  # raises if not a UUID
    assert isinstance(body["churn_prediction"], bool)
    assert 0.0 <= body["churn_probability"] <= 1.0


@pytest.mark.parametrize(
    "mutation",
    [
        {"tenure": -1},
        {"tenure": 101},
        {"MonthlyCharges": -0.01},
        {"TotalCharges": -1},
        {"Contract": "Three year"},
        {"gender": "Robot"},
        {"SeniorCitizen": 2},
        {"SeniorCitizen": "0"},
        {"decision_threshold": -0.1},
        {"decision_threshold": 1.1},
        {"unknown_field": "x"},
    ],
)
def test_invalid_inputs_are_rejected(client, mutation):
    response = client.post("/predict", json={**VALID_CUSTOMER, **mutation})

    assert response.status_code == 422


def test_missing_field_is_rejected(client):
    payload = {key: value for key, value in VALID_CUSTOMER.items() if key != "tenure"}

    response = client.post("/predict", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "missing"


def test_invalid_json_and_content_type_are_rejected(raw_client):
    assert raw_client.post(
        "/predict", content="not json", headers={"Content-Type": "application/json"}
    ).status_code == 422
    assert raw_client.post(
        "/predict", content="", headers={"Content-Type": "application/json"}
    ).status_code == 422
    assert raw_client.post("/predict", data="x=1").status_code == 422


def test_nan_payload_returns_500_instead_of_422(raw_client):
    """Known defect: NaN in the validation error cannot be JSON-encoded.

    Pydantic correctly rejects NaN, but the default RequestValidationError
    handler echoes the offending value and Starlette's JSON encoder refuses
    non-finite floats, so the client receives a 500.
    """
    body = json.dumps(VALID_CUSTOMER).replace("114.05", "NaN")

    response = raw_client.post(
        "/predict", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error."}


def test_positive_infinity_is_rejected(raw_client):
    body = json.dumps(VALID_CUSTOMER).replace("114.05", "Infinity")

    response = raw_client.post(
        "/predict", content=body, headers={"Content-Type": "application/json"}
    )

    # Reaches the model because inf >= 0 passes validation; pandas then
    # raises and the route converts it to 422 with an implementation detail.
    assert response.status_code == 422
    assert "infinity" in response.json()["detail"].lower()


def test_error_bodies_do_not_leak_tracebacks(client):
    response = client.post("/predict", json={**VALID_CUSTOMER, "Contract": "bad"})

    body = response.text
    assert "Traceback" not in body
    assert "File \"" not in body


def test_health_and_ready(raw_client):
    health = raw_client.get("/health")
    ready = raw_client.get("/ready")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["model_loaded"] is True

    assert ready.status_code == 200
    assert ready.json() == {
        "status": "ready",
        "model_loaded": True,
        "model_version": "audit-model",
    }


def test_service_reads_threshold_from_artifact_when_not_configured():
    service = ModelService(MODEL_PATH, decision_threshold=None)

    metadata = json.loads(
        (Path(MODEL_PATH).parent / "decision_threshold.json").read_text()
    )

    assert service.default_threshold == metadata["decision_threshold"]
