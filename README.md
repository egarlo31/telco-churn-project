# Telco Customer Churn Prediction Platform

Predicts which telecom customers are likely to cancel their service, so a
retention team can contact them first. This repository contains the whole
path from raw data to a working application:

- **Model:** a calibrated LightGBM classifier trained on the IBM Telco
  dataset (7,043 customers), with reproducible notebooks and a benchmark
  against 11 other model families. On the test set it reaches 0.847 ROC-AUC
  and detects 85% of the customers who leave, at 47% precision.
- **Application:** a React dashboard to manage customers and request
  predictions, a secured Spring Boot API, a FastAPI inference service and a
  PostgreSQL database that stores every prediction.
- **Operations:** Docker Compose for local use, plus Kubernetes manifests,
  Terraform for AWS and CI with automated tests.

It is a portfolio project, verified for local and demonstration use. The
Kubernetes and AWS deployments have not been run on real infrastructure.

**Release: v1.0.0** (post-audit remediation; see
`docs/REMEDIATION_REPORT.md`).

## Objective

Predict which telecom customers are likely to cancel their service,
prioritizing the identification of churners while keeping false positives
under control. The decision threshold is selected from cross-fitted
validation data and business costs, never from the test set.

## System architecture

```
                     HTTP Basic + (TLS at the edge)
 Browser --> Nginx/React SPA (frontend) ----+
             /api reverse proxy           v
                          +----------------------------------------+
                          |  Spring Boot API (orchestration)       |
                          |  - Spring Security (HTTP Basic)        |
                          |  - Customer CRUD                       |
                          |  - Prediction workflow + persistence   |
                          +------------------+---------------------+
                                             | HTTP (RestClient, timeouts)
                                             | 502 / 504 error mapping
                                             v
                          +----------------------------------------+
                          |  FastAPI inference service             |
                          |  - Loads the fitted pipeline at startup |
                          |  - Validates raw customer features     |
                          |  - Applies the optimized threshold     |
                          +------------------+---------------------+
                                             | joblib artifact
                                             v
                          +----------------------------------------+
                          |  LightGBM + sigmoid calibration        |
                          |  (preprocessing inside the artifact)   |
                          +----------------------------------------+

  Spring Boot API ------> PostgreSQL (customers, prediction_requests, predictions)
```

The Spring Boot service orchestrates business operations and owns
persistence. FastAPI owns ML inference and is not published outside the
Compose/Kubernetes network. Preprocessing is never re-implemented: the
serialized pipeline is the single source of truth, preventing
training-serving skew.

## Technology stack

| Layer | Technology |
|---|---|
| ML | scikit-learn 1.9, LightGBM 4.7, SHAP 0.54, pandas 3.0, NumPy 2.5 |
| Inference API | FastAPI 0.141, Pydantic 2.13, Uvicorn 0.52 |
| Frontend | React 19, TypeScript 6 (strict), Vite 8, Tailwind CSS 4, React Hook Form, Zod, Vitest, Playwright, Nginx |
| Orchestration API | Spring Boot 3.5, Spring Security, Spring Data JPA, Flyway, Java 21 |
| Database | PostgreSQL 17 |
| Containers | Docker, Docker Compose |
| Orchestration | Kubernetes manifests (optional) |
| Infrastructure | Terraform (AWS ECS Fargate, RDS, ECR, ALB) |
| CI | GitHub Actions |

## Machine learning methodology

### Data

- IBM Telco Customer Churn dataset: 7,043 customers, 19 predictors, 26.5% churn.
- `customerID` is dropped (identifier) and `Churn` is the target (0/1).
- 11 blank `TotalCharges` values all belong to customers with `tenure = 0`;
  they stay missing in the split and are imputed with `0` inside the pipeline.
- Stratified 80/20 split (`random_state=42`): 5,634 train / 1,409 test.
- All selection, tuning, calibration and threshold optimization use training
  data only.

### Preprocessing (`notebooks/03_preprocessing_pipeline.ipynb`)

- Fit exclusively on `X_train`, inside the pipeline.
- Numerical (`tenure`, `MonthlyCharges`, `TotalCharges`): constant imputer
  (`0`) + `StandardScaler`.
- Categorical: `OneHotEncoder(handle_unknown="ignore")`.
- `SeniorCitizen` passes through as a binary numeric feature.
- Result: 45 encoded features.

### Model selection and tuning (notebooks 04-06)

- Stratified cross-validation, optimizing F1 for the churn class.
- Five finalists tuned with `GridSearchCV` / `RandomizedSearchCV`.
- All stochastic estimators are seeded (`random_state=42`); CV folds are
  explicit and seeded; LightGBM uses `deterministic=True` and
  `force_col_wise=True`.
- Tuned CV F1: **LightGBM 0.6385**, Logistic Regression 0.6298,
  SVM 0.6254, Gaussian NB 0.5959, Gradient Boosting 0.5875.
- Selected model: LightGBM (`class_weight='balanced'`,
  `n_estimators=300`, `learning_rate=0.01`, `max_depth=5`,
  `num_leaves=63`, `colsample_bytree=0.7`).

### Probability calibration (`notebooks/10_calibration_analysis.ipynb`)

Raw LightGBM probabilities are strongly overestimated (OOF ECE **0.141**,
mean probability 40.6% vs 26.5% observed) because of class weighting.
Five variants were compared with repeated, cross-fitted 5-fold OOF
evaluation, three seeds, calibrators fitted only on inner folds:

| Method | Brier | Log loss | ECE | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| **LightGBM + sigmoid (selected)** | **0.1339** | **0.4124** | 0.0164 | **0.8482** | **0.6650** |
| LightGBM + isotonic | 0.1341 | 0.4133 | **0.0137** | 0.8470 | 0.6631 |
| LightGBM unweighted | 0.1341 | 0.4133 | 0.0156 | 0.8478 | 0.6644 |
| LightGBM uncalibrated | 0.1593 | 0.4774 | 0.1410 | 0.8478 | 0.6644 |
| Logistic Regression | 0.1652 | 0.4906 | 0.1483 | 0.8456 | 0.6577 |

Selection rule: preserve ROC-AUC and PR-AUC within 0.005 of the
uncalibrated baseline, minimize Brier, break ties by log loss and simplicity.
ECE is reported but is not the selection criterion.

### Threshold optimization (`notebooks/07_threshold_optimization.ipynb`)

- Thresholds are optimized on **calibrated, cross-fitted OOF probabilities**.
- Cost-based objective: `FP * cost_FP + FN * cost_FN`.
- **The costs are hypothetical assumptions**, not company data:
  `cost_FP = 100` (retention incentive), `cost_FN = 500` (lost margin).
- Selected threshold: **0.20** (F1-optimal reference: 0.33; the exact cost
  minimum is 0.17, resolved to 0.20 by the documented 1%-plateau / highest-F1
  tie-break). Uncalibrated reference: cost-optimal 0.34, F1-optimal 0.54.
- Exported to `artifacts/decision_threshold.json`, including the model
  artifact name, calibration method and both thresholds.

### Explainability (`notebooks/09_model_explainability.ipynb`)

- TreeSHAP on the **raw LightGBM model** (margin space), aggregated back to
  original columns.
- Calibration is monotonic, so SHAP still explains what drives risk; the
  served probability is the calibrated one, and the notebook shows both.

## Actual evaluation results

All numbers come from executed notebooks; none are hand-written estimates.

### Out-of-fold (training data only)

| Metric | Uncalibrated | Calibrated (served) |
|---|---|---|
| ROC-AUC | 0.8482 | 0.8483 |
| PR-AUC | 0.6644 | 0.6641 |
| Brier | 0.1588 | 0.1339 |
| ECE | 0.1404 | 0.0152 |

### Final test evaluation (single pass, threshold locked beforehand)

| Metric | Calibrated (served) | Uncalibrated reference |
|---|---|---|
| ROC-AUC | 0.8472 | 0.8467 |
| PR-AUC | 0.6628 | 0.6635 |
| Brier | **0.1349** | 0.1611 |
| Log loss | **0.4143** | 0.4818 |
| ECE | **0.0226** | 0.1433 |
| Mean probability | 0.2669 | 0.4087 |

Observed churn rate: 0.2654.

| Operating point | Precision | Recall | F1 | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|
| Calibrated @ 0.20 (served) | 0.474 | **0.850** | 0.609 | 318 | 353 | 56 | 682 |
| Calibrated @ 0.50 | **0.666** | 0.537 | 0.595 | 201 | 101 | 173 | 934 |
| Uncalibrated @ 0.34 | 0.447 | **0.901** | 0.598 | 337 | 417 | 37 | 618 |

Bootstrap 95% intervals (1,000 resamples):

| Metric | Point estimate | 95% CI |
|---|---|---|
| ROC-AUC | 0.8472 | [0.8255, 0.8675] |
| PR-AUC | 0.6627 | [0.6107, 0.7127] |
| Brier | 0.1347 | [0.1242, 0.1444] |
| F1 @ served threshold | 0.6076 | [0.5711, 0.6410] |
| F1 @ 0.50 | 0.5942 | [0.5484, 0.6375] |

The optimized threshold trades precision for recall, as the 5:1 FN/FP cost
assumption implies. The calibrated probabilities are now usable as
frequencies (mean 0.267 vs observed 0.265).

### LightGBM vs Logistic Regression (OOF, paired bootstrap)

| Metric | Logistic Regression | LightGBM |
|---|---|---|
| ROC-AUC | 0.8456 | 0.8482 |
| PR-AUC | 0.6569 | 0.6644 |
| F1 @ 0.5 | 0.6292 | 0.6322 |

| Difference (LightGBM - LR) | Mean | 95% CI | Share of resamples > 0 |
|---|---|---|---|
| ROC-AUC | 0.0026 | [-0.0016, 0.0067] | 89.2% |
| PR-AUC | 0.0075 | [-0.0059, 0.0197] | 88.1% |

**Honest interpretation:** LightGBM is slightly ahead, but both intervals
include zero. The advantage is marginal and not statistically conclusive;
Logistic Regression remains a defensible, cheaper alternative.

### Architecture benchmark (`experiments/`)

Would another model do better? Eleven families were compared with the served
one: six PyTorch networks (MLP, MLP with periodic embeddings, ResNet, DCNv2,
FT-Transformer, TabM) and five classical models. Nested cross-validation
(5 outer x 4 inner folds, 3 seeds, 12 configurations per family) on the
training split only; the test set was not used.

| Model | ROC-AUC | PR-AUC | Log loss | Accuracy @ 0.5 |
|---|---|---|---|---|
| Served LightGBM + logistic regression on new features (average) | **0.8509** | 0.6718 | **0.4091** | 0.807 |
| Logistic regression on new features | 0.8500 | **0.6719** | 0.4102 | **0.809** |
| Average of the five classical families | 0.8498 | 0.6689 | 0.4106 | 0.807 |
| Tuned LightGBM / XGBoost / CatBoost | 0.8495 | 0.668 | 0.411 | 0.806-0.807 |
| **Served model** | 0.8482 | 0.6650 | 0.4124 | 0.805 |
| Best network (TabM) | 0.8480 | 0.6632 | 0.4132 | **0.809** |
| FT-Transformer | 0.8469 | 0.6590 | 0.4150 | 0.806 |

**Conclusion:** no other architecture clearly beats the served model on
ROC-AUC or PR-AUC, and very different models reach the same ceiling, so the
limit appears to be the information in the data. Averaging the served model
with a logistic regression on engineered features (log tenure, contract x
internet interactions) does help consistently, but only by 0.0027 ROC-AUC (95%
CI 0.0013 to 0.0040), with no gain in tuned F1. That does not justify serving
and recalibrating two models, so the served model is unchanged. The features
were designed on the same training data, so the gain may be slightly optimistic.

```bash
pip install -r requirements-dl.txt             # adds PyTorch
python -m experiments.run_benchmark            # networks use Metal (MPS) if available
python -m experiments.summarize                # table with confidence intervals
python -m experiments.features                 # ablation per feature group
python -m experiments.feature_candidates       # new features vs the served model
```

Finished folds are kept in `experiments/cache/`, so the benchmark resumes.
Results: `data/processed/architecture_benchmark.csv`, `feature_ablation.csv`
and `feature_candidates.csv`.

### Global SHAP importance (test population, raw model)

| Original feature | Mean absolute SHAP | Share |
|---|---|---|
| Contract | 0.856 | 34.1% |
| tenure | 0.265 | 10.6% |
| OnlineSecurity | 0.256 | 10.2% |
| InternetService | 0.222 | 8.8% |
| MonthlyCharges | 0.170 | 6.8% |

### Previous test-set exposure

Notebook 04 scored the baseline models on the test set. Notebooks 05-06 only
used it for schema assertions; 07 and 10 never load it. Model, calibration and
threshold selection used training data only, but the test set **has been seen
once**. The numbers above are a confirmatory second look, not a pristine
holdout, and must not be used for further iteration.

## API documentation

### Spring Boot API (port 8080) - HTTP Basic authentication

All `/api/**` endpoints require HTTP Basic credentials
(`APP_AUTH_USERNAME` / `APP_AUTH_PASSWORD`). Health endpoints are public.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/customers` | Create a customer (201) |
| GET | `/api/customers/{customerId}` | Read a customer |
| GET | `/api/customers?page=0&size=20` | Paginated list |
| PUT | `/api/customers/{customerId}` | Update a customer |
| DELETE | `/api/customers/{customerId}` | Delete (cascades predictions) |
| POST | `/api/predictions` | Call FastAPI and persist request + result (201) |
| GET | `/api/predictions/{requestId}` | Latest stored prediction for a request |
| GET | `/api/health` | Public health string |
| GET | `/actuator/health` | Actuator health (probes) |

```bash
export APP_AUTH_USERNAME=telco
export APP_AUTH_PASSWORD=...

curl -u "$APP_AUTH_USERNAME:$APP_AUTH_PASSWORD" \
  -X POST http://localhost:8080/api/customers \
  -H 'Content-Type: application/json' \
  -d '{"customerId":"E2E-001","gender":"Female","seniorCitizen":0,
       "partner":"No","dependents":"No","phoneService":"Yes",
       "multipleLines":"No","internetService":"Fiber optic",
       "onlineSecurity":"No","onlineBackup":"No","deviceProtection":"No",
       "techSupport":"No","streamingTv":"No","streamingMovies":"No",
       "contract":"Month-to-month","paperlessBilling":"Yes",
       "paymentMethod":"Electronic check","tenure":2,
       "monthlyCharges":70.70,"totalCharges":151.65,"churn":null}'

curl -u "$APP_AUTH_USERNAME:$APP_AUTH_PASSWORD" \
  -X POST http://localhost:8080/api/predictions \
  -H 'Content-Type: application/json' \
  -d '{"customerId":"E2E-001"}'
```

Errors use a consistent body (`ApiError`), with `fieldErrors` for validation
failures. Upstream inference failures map to **502** (unavailable, malformed
response, upstream error) or **504** (connect/read timeout). If the model
rejects stored attributes (customers saved under older rules), the API answers
**400** and asks to correct the customer.

Customer rules: `tenure` 0-100, charges up to 99,999,999.99 with at most two decimals, `customerId`
without `/ \ ; %`, and add-ons consistent with their base service
(`"No phone service"` / `"No internet service"` if and only if
`phoneService` / `internetService` is `"No"`), as in the training data.

### FastAPI inference service (internal, port 8000)

Not published outside the Compose/Kubernetes network. With the development
override:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
open http://localhost:8000/docs
```

| Method | Path | Purpose |
|---|---|---|
| POST | `/predict` | Churn probability and decision for raw features |
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness (model loaded) |

`POST /predict` takes the 19 raw customer columns plus an optional
`decision_threshold` (0-1) and returns:

```json
{
  "request_id": "47254026-9e18-4673-b75b-56024278b7b5",
  "churn_probability": 0.326,
  "churn_prediction": false,
  "decision_threshold": 0.2,
  "model_version": "lightgbm-sigmoid-calibrated-v1"
}
```

Non-finite numbers (`NaN`, `Infinity`, `-Infinity`) are rejected with a
JSON-serializable 422 response.

## Repository structure

```
.
├── app/                          FastAPI service (config, logging, routes, services, schemas)
├── artifacts/                    Pipeline, calibration, threshold, metrics and metadata
├── data/
│   ├── raw/                      Original Telco CSV
│   └── processed/                Audits, CV summaries, train/test splits
├── database/
│   ├── migrations/               Flyway migrations (canonical DDL)
│   ├── scripts/                  Dataset loader and JPA entity generator
│   ├── test/                     PostgreSQL constraint tests + runner
│   ├── schema.sql                psql entry point for the migrations
│   ├── seed.sql                  Idempotent development seed
│   └── queries.sql               Operational queries
├── springboot/                   Spring Boot API (security, CRUD, prediction) + tests
├── experiments/                  Architecture and feature benchmarks (PyTorch, boosting)
├── frontend/                     React SPA (dashboard, customers, prediction, model info)
│                                 + Vitest unit tests + Playwright E2E + Nginx/Dockerfile
├── notebooks/                    01-10: audit -> EDA -> preprocessing -> models -> tuning ->
│                                 threshold -> evaluation -> explainability -> calibration
├── tests/                        Python tests; tests/audit keeps the independent audit snapshot
├── k8s/                          Kubernetes manifests, NetworkPolicies + local guide
├── infra/terraform/              AWS infrastructure as code
├── scripts/                      Deployment, destruction and notebook runners
├── reports/figures/              Figures generated by notebooks 07-10
├── compose.yaml                  Default local stack (frontend 3000 + Spring 8080, localhost)
├── compose.dev.yaml              Development override (publishes PostgreSQL/FastAPI)
├── Dockerfile                    FastAPI image
├── Makefile                      Single-command workflows
├── requirements*.txt             Pinned dependencies
├── LICENSE                       MIT
└── README.md
```

## Local deployment

Prerequisites: Docker with Compose.

```bash
cp .env.example .env
# set POSTGRES_PASSWORD, APP_AUTH_USERNAME and APP_AUTH_PASSWORD
make deploy-local
```

This starts PostgreSQL 17, FastAPI, Spring Boot and the React dashboard.
Spring Boot runs the Flyway migrations on startup. Open:

- **Dashboard: http://localhost:3000** (browser entry point)
- Spring API: http://localhost:8080/api/health (HTTP Basic for `/api/**`)

The frontend (3000) and the Spring API (8080) bind to `127.0.0.1`;
PostgreSQL and FastAPI stay on the Compose network. The Nginx container
serves the SPA and proxies `/api/` to Spring Boot, forwarding the
`Authorization` header.

For direct database or FastAPI access (development only):

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
# PostgreSQL localhost:5433, FastAPI http://localhost:8000/docs
```

```bash
make seed              # development seed data
make destroy-local     # confirmation required; deletes the database volume
```

### Running without Docker

```bash
.venv/bin/pip install -r requirements-dev.txt
uvicorn app.main:app --reload             # FastAPI
cd springboot && mvn spring-boot:run      # Spring Boot
```

Spring Boot needs PostgreSQL, `DB_PASSWORD` (or `POSTGRES_PASSWORD`) and
`APP_AUTH_PASSWORD` in the environment.

## Kubernetes deployment

Manifests live in `k8s/` and are validated against Kubernetes schemas
(kubeconform). See `k8s/README.md`. Features: ConfigMap, Secret references,
probes, resource limits, PostgreSQL StatefulSet + PVC, the React/Nginx
frontend, versioned image tags (no `:latest`) and default-deny
NetworkPolicies. Deployment has **not** been verified on a live cluster.

## AWS deployment

Terraform provisions a cost-conscious architecture: ECS Fargate, ECR, RDS
PostgreSQL, an ALB, VPC with public/private subnets (no NAT gateway), IAM
least privilege, CloudWatch logs, and RDS-managed credentials in Secrets
Manager.

```bash
./scripts/bootstrap-terraform-state.sh --yes   # creates the encrypted state bucket
cp infra/terraform/backend.tf.example infra/terraform/backend.tf
cd infra/terraform && cp terraform.tfvars.example terraform.tfvars
cd ../.. && make deploy-aws                      # plan + explicit approval
make destroy-aws                                # destroy plan + explicit approval
# IMAGE_TAG=v1.0.0 make deploy-aws pins the release tag; see infra/terraform/README.md
```

HTTPS on the ALB requires `acm_certificate_arn`; HTTP redirects to HTTPS once a
certificate is configured. No AWS resources have been created by this project,
and the Terraform has only been validated statically.

**Estimated cost** (us-east-1, estimates only): ~**$45-50 / month** for the
development profile (ALB ~$16, RDS ~$14-17, two Fargate tasks ~$9, plus
storage/logs). Production settings (multi-AZ, longer retention) cost more.
See `infra/terraform/README.md`.

## Testing and validation

```bash
make test               # active suites: Python, Java, PostgreSQL, audit-state, ML gates, frontend unit
make validate           # comprehensive: test + lint + frontend typecheck/build + static infra
                        # + snapshot drift check + Playwright E2E (isolated deployment)
make validate-fast      # the same without the Playwright E2E deployment
make tree               # repository architecture (generated files excluded)
make lint               # ruff + eslint
make test-quality       # ML quality gates only
make test-e2e           # isolated four-service deployment + Playwright browser tests
make test-audit-history # historical audit snapshot signature check
make test-notebooks     # re-execute every notebook in place (slow; developer tool)
```

`validate` needs `.venv` (`requirements-dev.txt`), Node.js 22+, `mvn` + JDK 21,
Docker (daemon, for E2E), `kubectl`, `terraform` and `kubeconform`. Terraform and kubeconform may
also be placed in `.tools/`; every missing prerequisite produces an explicit
error, never a silent skip.

| Active suite | Result |
|---|---|
| Python project tests (FastAPI, contracts, version policy, features) | 56 passed |
| ML quality gates | 13 passed |
| Active remediation-state audit tests | 12 passed |
| Java tests (unit, slice, H2 integration, security) | 78 passed |
| PostgreSQL schema/constraint tests | passed |
| Frontend unit tests (Vitest) | 44 passed |
| Frontend lint / typecheck / production build | passed |
| Playwright browser E2E (isolated stack) | 11 passed |
| Notebooks 01-10 | executed successfully (04-10 re-executed in v1.0.0 finalisation) |

## Active and historical test suites

- **Active** (must pass): `tests/test_*.py`, `tests/quality/`,
  `tests/audit/test_remediation_state.py`, the Java suites and
  `database/test/`.
- **Historical snapshot** (preserved for traceability):
  `tests/audit/test_ml_audit.py` and `tests/audit/test_fastapi_audit.py`.
  Its 39 tests contain **nine failures** caused by intentional behavioural
  changes or stale assumptions from before remediation (for example a test
  that asserted the NaN/500 defect, old threshold constants and an old artifact
  JSON layout). `scripts/check_audit_snapshot.py` runs the snapshot and fails if
  the failure set differs from the nine documented tests - a new failure is a
  regression and a newly passing test means the snapshot needs review. Nothing
  is skipped or weakened.

## ML quality gates

Anchored on the 95% bootstrap interval of the accepted model's OOF
predictions and documented in `tests/quality/test_ml_quality_gates.py`:

| Metric | Gate | Baseline | Rationale |
|---|---|---|---|
| ROC-AUC | >= 0.83 | 0.8483 [0.8379, 0.8584] | Ranking quality |
| Average precision | >= 0.63 | 0.6641 [0.6379, 0.6905] | Imbalance-aware summary |
| Brier | <= 0.15 | 0.1339 [0.1290, 0.1391] | Proper score: calibration + sharpness |
| Log loss | <= 0.45 | 0.4122 [0.3993, 0.4258] | Proper score, penalizes confident errors |
| ECE (15 bins) | <= 0.05 | 0.0152 [0.0147, 0.0291] | Human-readable calibration alarm |

Gates are regression alarms, not selection criteria, and never use the test
set. The suite also checks dataset schema, split separation, leakage
prevention, estimator seeds, CV reproducibility, model-artifact integrity,
model/threshold compatibility, prediction regression, calibration and
training-serving consistency.

## Security considerations

- HTTP Basic authentication on all business endpoints (single static user).
- Credentials come from the environment / Secrets Manager; nothing is
  hardcoded or committed.
- The dashboard keeps credentials **in memory only** (never localStorage or
  sessionStorage); a page reload requires signing in again.
- Nginx serves the SPA with a strict Content-Security-Policy and forwards
  `Authorization` to Spring Boot; the browser never talks to FastAPI directly.
- PostgreSQL and FastAPI are not published to the host by default; the
  frontend and Spring Boot entry points bind to `127.0.0.1`.
- Kubernetes manifests use non-root numeric users, drop capabilities,
  `RuntimeDefault` seccomp, read-only root filesystems and default-deny
  NetworkPolicies.
- Application containers run as non-root UIDs **10001** (FastAPI) and
  **10002** (Spring Boot); the official PostgreSQL image runs as UID **999**
  (`fsGroup: 999` on its StatefulSet).
- Request payloads are validated by Pydantic, Jakarta Validation and database
  CHECK constraints; non-finite numbers are rejected.
- All SQL access goes through JPA; dataset scripts use parameterized queries.
- The AWS execution role can read only the two required secrets and write the
  two log groups.
- RDS manages the master password; no database password is written to
  Terraform state.
- Error responses do not leak stack traces.

## Known limitations

- **Single static API user**, no roles, no rotation. HTTP Basic is only safe
  over TLS; TLS is configured at the ALB but has not been verified live.
- The dashboard stores credentials in memory, so refreshing the page logs the
  user out (by design).
- The internal FastAPI service has no authentication of its own: it relies on
  network isolation.
- The threshold is driven by **hypothetical costs**, not company economics.
- Calibration and hyperparameters were selected on the same training data, so
  a small selection bias remains in the reported OOF numbers.
- The test set was exposed once in notebook 04; the headline metrics are a
  second look.
- LightGBM's edge over Logistic Regression is small and not conclusive.
- No drift monitoring, retraining automation, feature store or fairness
  evaluation.
- The public dataset is static; performance on live traffic is unmeasured.

## Readiness: local/demo versus production

The project is verified for **local and demonstration** use: the full
four-service Docker Compose stack builds and runs, the dashboard authenticates,
creates customers, requests real predictions and persists them, the stack
survives a database restart, and `make validate` passes. It is **not** declared
production-ready: Kubernetes, AWS and live HTTPS are unverified, the API uses a
single static credential, and no drift or fairness monitoring exists. See
`docs/VALIDATION_REPORT.md`.

## Unverified functionality

Implemented and statically validated, but **not executed against real
infrastructure**:

- Kubernetes deployment on a live cluster (manifests validated only).
- AWS provisioning (Terraform `fmt`/`validate` only; no plan against an AWS
  account, no resources created).
- HTTPS on the ALB (requires an ACM certificate and a live environment).
- `scripts/deploy-aws.sh`, `scripts/destroy-aws.sh` and
  `scripts/deploy-k8s.sh` end to end.
- GitHub Actions execution and branch protection settings (see `docs/CI.md`).
- Cloud cost estimates (not billing data).

Everything else - notebooks, Python/Java/PostgreSQL tests, audit-state and
quality gates, the full Docker Compose stack (prediction flow, authentication,
persistence, restart behaviour) - was executed in this repository.

## Reproducibility

- Library versions are pinned in `requirements*.txt` and
  `springboot/pom.xml`.
- All stochastic estimators and CV splits are seeded (`random_state=42`).
  Cross-platform floating-point differences are handled with tolerances, never
  exact equality.
- `artifacts/model_metadata.json` records library versions and SHA-256 hashes
  of both model artifacts, the threshold, the calibration selection and the
  train/test splits.
- JSON artifacts carry an explicit `schema_version` validated by
  `app/core/contracts.py`.
- Splits are persisted in `data/processed/splits/`, so notebooks never
  recreate them.
- The threshold JSON names its model artifact; the inference service refuses a
  mismatched pair.
- Run the notebooks in dependency order: 01-06, **10**, 07, 08, 09. Notebook 10
  writes the calibrated model that 07-09 read. `scripts/execute_notebooks.sh`
  and the reproducibility check already use this order.
- `scripts/verify_ml_reproducibility.sh` re-executes notebooks in a sandbox and
  compares artifacts with documented tolerances (also wired to the scheduled
  `ml-reproducibility` workflow).

## License

Code released under the [MIT License](LICENSE). The Telco Customer Churn
dataset in `data/` is IBM sample data: it is not covered by this license and
remains subject to its original terms.
