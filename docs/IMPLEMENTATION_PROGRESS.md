# Implementation progress

Checklist used while turning the Telco Churn project into a production-ready
portfolio project. Every item is verified by executing the corresponding
command, never assumed.

## Phase 1 - Repository audit

- [x] Inspect notebooks 01-06, data splits, artifacts, FastAPI, Spring Boot, database, Docker and dependencies.
- [x] Fix `models/` references to the intended `artifacts/` directory (notebooks 03, 04, 05; notebooks re-executed).
- [x] Record audit findings (README "Previous test-set exposure", this checklist).

Audit highlights:

- Notebooks 03-05 loaded `../models/preprocessor.joblib` while the artifact lives in `artifacts/`.
- Notebook 04 scored the baseline models on the held-out test set. This is the only
  previous test-set exposure and is documented in notebook 08 and the README.
- FastAPI was a stub that echoed the request; no model was loaded.
- Spring Boot only had entities, repositories and a health endpoint.
- `database/schema.sql` mixed DDL with ad-hoc SELECT statements; no indexes,
  timestamps or migrations existed.
- Docker Compose only started PostgreSQL; there was no application container.
- Dependencies were unpinned and no Python or Java tests existed.

## Phase 2 - Machine learning

- [x] Fix notebook paths and re-execute notebooks 01-06.
- [x] 07_threshold_optimization.ipynb (out-of-fold probabilities, cost-based threshold).
- [x] 08_final_model_evaluation.ipynb (single final test evaluation, exposure analysis).
- [x] 09_model_explainability.ipynb (global and individual SHAP).
- [x] Export pipeline, threshold, metrics and metadata.
- [x] Pin dependencies (`requirements.txt`, `requirements-ml.txt`, `requirements-dev.txt`).

Verified: all nine notebooks execute; `artifacts/decision_threshold.json`,
`evaluation_metrics.json`, `model_metadata.json`, OOF/test predictions and SHAP
importance are exported; artifact SHA-256 hashes match the metadata.

## Phase 3 - FastAPI inference service

- [x] Model loading at startup, schemas, validation, `/predict`, `/health`, `/ready`.
- [x] Structured JSON logging and error handling.
- [x] Unit and integration tests (16 passed).

## Phase 4 - Spring Boot backend

- [x] DTOs and validation, customer CRUD, prediction service, FastAPI client.
- [x] Global exception handling, configurable timeouts, transactions, persistence.
- [x] Unit, web-slice and H2 integration tests (29 passed).

## Phase 5 - PostgreSQL

- [x] Schema, keys, constraints, indexes, Flyway migrations, seed data.
- [x] Database integration tests (`database/test/run_database_tests.sh`, passed).

## Phase 6 - Docker

- [x] Production Dockerfiles for FastAPI and Spring Boot (non-root users).
- [x] Complete Compose stack (PostgreSQL, FastAPI, Spring Boot, volumes, health checks, internal network).
- [x] Verified `docker compose up -d --build` and the end-to-end
  Spring Boot -> FastAPI -> PostgreSQL prediction flow.

## Phase 7 - Kubernetes

- [x] Manifests: deployments, services, ConfigMap, Secret reference, probes,
  resource requests/limits, PostgreSQL StatefulSet with PVC.
- [x] Render with `kubectl kustomize` and validate with kubeconform (8/8 valid).
- [ ] Deploy to a live cluster - no cluster available in this environment (documented as unverified).

## Phase 8 - AWS

- [x] Terraform: ECS Fargate, ECR, RDS PostgreSQL, VPC, IAM, CloudWatch, Secrets Manager, ALB.
- [x] Deployment and destruction scripts showing the plan and requiring approval.
- [x] `terraform fmt` + `terraform validate` pass. No resources were created (requires user approval).

## Phase 9 - CI/CD

- [x] GitHub Actions: Python tests + lint, Java tests, PostgreSQL tests, Docker builds,
  Terraform validation, Kubernetes manifest validation. No cloud deployment job.

## Phase 10 - Single-command deployment

- [x] Makefile: `deploy-local`, `deploy-k8s`, `deploy-aws`, `test`, `destroy-local`, `destroy-aws`.
- [x] Scripts validate prerequisites, fail fast and require confirmation for destructive/paid actions.

## Phase 11 - Documentation

- [x] README: objective, architecture, ML methodology, actual results, APIs, structure,
  local/Kubernetes/AWS deployment, testing, security, limitations, estimated costs, unverified items.
