from __future__ import annotations

import copy
import json

import pytest

from .conftest import VALID_CUSTOMER


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_ready(client):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "model_loaded": True,
        "model_version": "test-model",
    }


def test_predict_returns_probability(client):
    response = client.post("/predict", json=VALID_CUSTOMER)

    assert response.status_code == 200
    body = response.json()
    assert 0.0 <= body["churn_probability"] <= 1.0
    assert body["decision_threshold"] == 0.5
    assert body["model_version"] == "test-model"
    assert body["churn_prediction"] == (body["churn_probability"] >= 0.5)
    assert body["request_id"]


def test_predict_threshold_override_changes_label(client):
    response = client.post(
        "/predict",
        json={**VALID_CUSTOMER, "decision_threshold": 1.0},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["decision_threshold"] == 1.0
    # A churn probability of exactly 1.0 would still be positive at 1.0.
    assert body["churn_prediction"] == (body["churn_probability"] >= 1.0)


def test_predict_rejects_unknown_field(client):
    payload = copy.deepcopy(VALID_CUSTOMER)
    payload["customerID"] = "7590-VHVEG"

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


def test_predict_rejects_invalid_category(client):
    payload = copy.deepcopy(VALID_CUSTOMER)
    payload["Contract"] = "Three year"

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


def test_predict_rejects_negative_tenure(client):
    payload = copy.deepcopy(VALID_CUSTOMER)
    payload["tenure"] = -1

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


def test_predict_rejects_out_of_range_threshold(client):
    response = client.post(
        "/predict",
        json={**VALID_CUSTOMER, "decision_threshold": 1.5},
    )

    assert response.status_code == 422


def test_predict_rejects_missing_field(client):
    payload = copy.deepcopy(VALID_CUSTOMER)
    del payload["MonthlyCharges"]

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "raw_value"),
    [
        ("MonthlyCharges", "NaN"),
        ("MonthlyCharges", "Infinity"),
        ("MonthlyCharges", "-Infinity"),
        ("TotalCharges", "NaN"),
        ("TotalCharges", "Infinity"),
        ("tenure", "NaN"),
        ("decision_threshold", "NaN"),
    ],
)
def test_non_finite_values_are_rejected_with_json_422(client, field, raw_value):
    """Regression for the audit finding: NaN used to produce a 500."""
    payload = {**VALID_CUSTOMER, field: "__NON_FINITE__"}
    body = json.dumps(payload).replace('"__NON_FINITE__"', raw_value)

    response = client.post(
        "/predict",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/json")
    parsed = json.loads(response.text)  # must be valid JSON
    assert "detail" in parsed


def test_finite_floats_are_still_accepted(client):
    response = client.post(
        "/predict",
        json={**VALID_CUSTOMER, "MonthlyCharges": 0.0, "TotalCharges": 1234.56},
    )

    assert response.status_code == 200
    assert 0.0 <= response.json()["churn_probability"] <= 1.0
