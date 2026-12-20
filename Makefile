PYTHON ?= .venv/bin/python
PIP ?= .venv/bin/pip
MVN ?= mvn

# Prefer a globally installed tool, then the local .tools/ directory.
TF ?= $(if $(shell command -v terraform 2>/dev/null),$(shell command -v terraform),$(CURDIR)/.tools/terraform)
KUBECONFORM ?= $(if $(shell command -v kubeconform 2>/dev/null),$(shell command -v kubeconform),$(CURDIR)/.tools/kubeconform)
KUBECTL ?= kubectl

.DEFAULT_GOAL := help

.PHONY: help install test test-python test-java test-db test-active-audit test-quality \
	test-audit-history test-notebooks test-all lint validate compose-validate \
	k8s-validate terraform-validate seed db-up deploy-local deploy-k8s deploy-aws \
	destroy-local destroy-aws compose-logs

help:
	@echo "Telco Churn platform - available targets"
	@echo ""
	@echo "  install             Install Python development dependencies"
	@echo "  test                Active regression suites: Python, Java, PostgreSQL, remediation-state, ML quality gates"
	@echo "  validate            test + lint + Compose/Kubernetes/Terraform static validation + historical snapshot drift check"
	@echo "  test-audit-history  Check that the frozen audit snapshot fails ONLY on the 9 documented tests"
	@echo "  test-notebooks      Re-execute every notebook in place (slow; modifies outputs)"
	@echo "  lint                ruff on Python sources (historical snapshot excluded)"
	@echo "  deploy-local        Build and start the Docker Compose stack"
	@echo "  deploy-k8s          Build images and deploy to the current Kubernetes context"
	@echo "  deploy-aws          Terraform plan with approval, then provision AWS"
	@echo "  destroy-local       Stop the local stack and delete its volumes (confirmed)"
	@echo "  destroy-aws         Destroy the AWS stack after showing the plan (confirmed)"
	@echo ""
	@echo "Prerequisites for validate: .venv, mvn, docker, kubectl, terraform, kubeconform."
	@echo "Terraform/kubeconform can also be placed in .tools/ (see docs/VALIDATION_REPORT.md)."

install:
	$(PIP) install -r requirements-dev.txt

test: test-python test-java test-db test-active-audit test-quality

test-python:
	@test -x "$(PYTHON)" || { echo "ERROR: $(PYTHON) not found. Create the venv and install requirements-dev.txt."; exit 1; }
	$(PYTHON) -m pytest -q --ignore=tests/audit --ignore=tests/quality

test-java:
	@command -v $(MVN) >/dev/null 2>&1 || { echo "ERROR: mvn not found. Install Maven and a JDK 21+."; exit 1; }
	cd springboot && $(MVN) -q test

test-db:
	./database/test/run_database_tests.sh

# Active, current-behavior audit tests (the frozen snapshot lives in test-audit-history).
test-active-audit:
	@test -x "$(PYTHON)" || { echo "ERROR: $(PYTHON) not found. Create the venv and install requirements-dev.txt."; exit 1; }
	$(PYTHON) -m pytest -q tests/audit/test_remediation_state.py

# ML statistical gates and artifact-integrity checks.
test-quality:
	@test -x "$(PYTHON)" || { echo "ERROR: $(PYTHON) not found. Create the venv and install requirements-dev.txt."; exit 1; }
	$(PYTHON) -m pytest -q tests/quality

# The historical audit snapshot is kept frozen. This target passes only when
# exactly the nine documented tests fail: a new failure is a regression and a
# newly passing test means the snapshot needs review.
test-audit-history:
	@test -x "$(PYTHON)" || { echo "ERROR: $(PYTHON) not found. Create the venv and install requirements-dev.txt."; exit 1; }
	$(PYTHON) scripts/check_audit_snapshot.py

test-notebooks:
	./scripts/execute_notebooks.sh

test-all: test test-notebooks

lint:
	@test -x "$(PYTHON)" || { echo "ERROR: $(PYTHON) not found. Create the venv and install requirements-dev.txt."; exit 1; }
	.venv/bin/ruff check app tests database/scripts --exclude tests/audit

compose-validate:
	@command -v docker >/dev/null 2>&1 || { echo "ERROR: docker not found. Install Docker with the Compose plugin."; exit 1; }
	docker compose --env-file .env.example config --quiet

k8s-validate:
	@command -v $(KUBECTL) >/dev/null 2>&1 || { echo "ERROR: kubectl not found. Install kubectl."; exit 1; }
	@command -v $(KUBECONFORM) >/dev/null 2>&1 || { echo "ERROR: kubeconform not found. Install it or place it in .tools/kubeconform."; exit 1; }
	$(KUBECTL) kustomize k8s > /tmp/telco-k8s-rendered.yaml
	$(KUBECONFORM) -strict -summary /tmp/telco-k8s-rendered.yaml

terraform-validate:
	@command -v $(TF) >/dev/null 2>&1 || { echo "ERROR: terraform not found. Install it or place it in .tools/terraform."; exit 1; }
	cd infra/terraform && $(TF) fmt -check -recursive
	cd infra/terraform && $(TF) init -backend=false -input=false >/dev/null
	cd infra/terraform && $(TF) validate

# Comprehensive repository validation. Never deploys and never deletes
# containers, databases or volumes.
validate: lint test compose-validate k8s-validate terraform-validate test-audit-history

seed:
	docker compose exec -T db psql -U telco_app -d telco_churn -v ON_ERROR_STOP=1 -f - < database/seed.sql

db-up:
	docker compose up -d db

deploy-local:
	./scripts/deploy-local.sh

deploy-k8s:
	./scripts/deploy-k8s.sh

deploy-aws:
	./scripts/deploy-aws.sh

destroy-local:
	./scripts/destroy-local.sh

destroy-aws:
	./scripts/destroy-aws.sh

compose-logs:
	docker compose logs -f --tail=100
