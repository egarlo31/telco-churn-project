"""Independent audit checks for the post-remediation state.

The original audit snapshot (`test_ml_audit.py`, `test_fastapi_audit.py`) is
kept frozen for traceability. Several of its assertions described defects or
pre-remediation values and therefore fail by design after remediation. This
file re-checks the current contract without modifying the snapshot.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
import pytest
import yaml
from fastapi.testclient import TestClient
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from app.core.config import Settings
from app.main import create_app

from ..conftest import VALID_CUSTOMER

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = PROJECT_ROOT / "artifacts"


def _json(name: str) -> dict:
    return json.loads((ARTIFACTS / name).read_text())


def test_threshold_bundle_pairs_with_served_model():
    threshold = _json("decision_threshold.json")

    assert threshold["model_artifact"] == "selected_inference_pipeline.joblib"
    assert threshold["calibration_method"].startswith("sigmoid")
    assert 0 < threshold["decision_threshold"] < 1
    assert threshold["costs_are_hypothetical"] is True
    assert threshold["cost_false_positive"] == 100
    assert threshold["cost_false_negative"] == 500


def test_calibration_selection_used_training_data_only():
    selection = _json("calibration_selection.json")
    metrics = {row["method"]: row for row in selection["metrics_by_method"]}

    assert selection["selected_method"] == "sigmoid_lgbm"
    assert selection["test_data_used"] is False
    assert metrics["sigmoid_lgbm"]["brier_mean"] < metrics["uncalibrated_lgbm"]["brier_mean"]
    assert (
        metrics["sigmoid_lgbm"]["roc_auc_mean"]
        >= metrics["uncalibrated_lgbm"]["roc_auc_mean"] - 0.005
    )


def test_served_test_metrics_reproduce():
    test_data = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "splits" / "test.csv")
    y = test_data["Churn"].to_numpy()
    pipeline = joblib.load(ARTIFACTS / "selected_inference_pipeline.joblib")
    probabilities = pipeline.predict_proba(test_data.drop(columns="Churn"))[:, 1]

    metrics = _json("evaluation_metrics.json")
    assert roc_auc_score(y, probabilities) == pytest.approx(metrics["calibrated"]["roc_auc"])
    assert average_precision_score(y, probabilities) == pytest.approx(metrics["calibrated"]["pr_auc"])
    assert brier_score_loss(y, probabilities) == pytest.approx(metrics["calibrated"]["brier"])
    assert metrics["calibrated"]["brier"] < metrics["uncalibrated_reference"]["brier"]
    assert metrics["calibrated"]["ece"] < 0.05
    assert metrics["test_set_exposed_before"] is True


def test_nan_is_rejected_with_json_422():
    settings = Settings(
        model_path=ARTIFACTS / "selected_inference_pipeline.joblib",
        decision_threshold=0.5,
        model_version="audit",
        log_level="CRITICAL",
    )
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        body = json.dumps(VALID_CUSTOMER).replace("114.05", "NaN")
        response = client.post(
            "/predict", content=body, headers={"Content-Type": "application/json"}
        )

    assert response.status_code == 422
    assert "detail" in response.json()


def test_default_compose_only_publishes_the_entry_point():
    compose = yaml.safe_load((PROJECT_ROOT / "compose.yaml").read_text())

    # Internal services are reachable only on the Compose network.
    assert "ports" not in compose["services"]["db"]
    assert "ports" not in compose["services"]["fastapi"]

    # Public entry points are bound to localhost, never 0.0.0.0.
    assert compose["services"]["frontend"]["ports"] == [
        "127.0.0.1:${FRONTEND_PORT:-3000}:8080"
    ]
    assert compose["services"]["springboot"]["ports"] == [
        "127.0.0.1:${SPRING_PORT:-8080}:8080"
    ]

    # compose.dev.yaml uses the Compose-specific !override tag.
    class PermissiveLoader(yaml.SafeLoader):
        pass

    PermissiveLoader.add_constructor(
        "!override", lambda loader, node: loader.construct_sequence(node, deep=True)
    )
    dev = yaml.load(
        (PROJECT_ROOT / "compose.dev.yaml").read_text(), Loader=PermissiveLoader
    )
    assert dev["services"]["db"]["ports"] == ["127.0.0.1:5433:5432"]
    assert dev["services"]["fastapi"]["ports"] == ["127.0.0.1:8000:8000"]


def test_kubernetes_hardening_is_declared():
    network_policies = (PROJECT_ROOT / "k8s" / "networkpolicies.yaml").read_text()
    assert network_policies.count("kind: NetworkPolicy") >= 7
    assert "app: frontend" in network_policies

    for manifest in ["k8s/fastapi.yaml", "k8s/springboot.yaml", "k8s/frontend.yaml"]:
        text = (PROJECT_ROOT / manifest).read_text()
        assert "readOnlyRootFilesystem: true" in text
        assert "seccompProfile" in text
        assert "automountServiceAccountToken: false" in text


def test_kubernetes_images_are_pinned_and_frontend_is_deployed():
    kustomization = (PROJECT_ROOT / "k8s" / "kustomization.yaml").read_text()
    assert "frontend.yaml" in kustomization

    for service in ["fastapi", "springboot", "frontend"]:
        assert f"name: telco-churn/{service}" in kustomization

    for manifest in (PROJECT_ROOT / "k8s").glob("*.yaml"):
        assert ":latest" not in manifest.read_text(), manifest.name


def test_terraform_no_longer_stores_a_database_password():
    terraform = "\n".join(
        path.read_text() for path in (PROJECT_ROOT / "infra" / "terraform").glob("*.tf")
    )

    assert "manage_master_user_password = true" in terraform
    assert "random_password" not in terraform
    assert "aws_secretsmanager_secret.db_password" not in terraform


def test_terraform_deploys_frontend_and_routes_api_through_the_alb():
    terraform = PROJECT_ROOT / "infra" / "terraform"
    ecs = (terraform / "ecs.tf").read_text()
    alb = (terraform / "alb.tf").read_text()

    assert 'resource "aws_ecr_repository" "frontend"' in (terraform / "ecr.tf").read_text()
    assert 'resource "aws_ecs_service" "frontend"' in ecs
    assert 'name = "API_UPSTREAM"' in ecs
    assert '"/api/*"' in alb
    assert "aws_lb_target_group.frontend.arn" in alb


def test_terraform_images_use_versioned_tags_and_http_is_guarded():
    terraform = PROJECT_ROOT / "infra" / "terraform"
    variables = (terraform / "variables.tf").read_text()
    alb = (terraform / "alb.tf").read_text()

    for name in ["fastapi", "springboot", "frontend"]:
        block = variables.split(f'variable "{name}_image_tag"')[1].split("}")[0]
        assert "default" not in block, name
    assert "allow_insecure_open_http" in alb
    assert "aws_budgets_budget" in (terraform / "budget.tf").read_text()
    assert "automatically_after_days" in (terraform / "rds.tf").read_text()


def test_aws_scripts_are_two_step_show_full_plans_and_support_remote_state():
    scripts = PROJECT_ROOT / "scripts"
    deploy = (scripts / "deploy-aws.sh").read_text()
    destroy = (scripts / "destroy-aws.sh").read_text()
    build = (scripts / "build_and_push_aws.sh").read_text()
    common = (scripts / "aws-common.sh").read_text()

    assert "-target=aws_ecr_repository.frontend" in deploy
    assert deploy.index("build_and_push_aws.sh") < deploy.rindex("terraform apply")
    assert "sed -n" not in deploy + destroy
    assert "terraform show -no-color" in common
    assert "terraform.tfstate" not in destroy
    assert "terraform state list" in destroy
    assert ":latest" not in build


def test_terraform_https_and_redirect_are_configured():
    alb = (PROJECT_ROOT / "infra" / "terraform" / "alb.tf").read_text()

    assert 'protocol          = "HTTPS"' in alb
    assert "HTTP_301" in alb
    assert "acm_certificate_arn" in alb
