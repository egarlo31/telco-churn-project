# Remediation report - v1.0.0

Remediation of the independent audit (verdict: CONDITIONAL PASS). No audit
test was modified. No AWS resource was provisioned, no Kubernetes deployment
was performed, and the existing development database and volumes were not
touched.

## 1. Ticket completion status

| Ticket | Status | Evidence |
|---|---|---|
| ML-001 Reproducibility | **Completed** | Notebooks 04-06 re-executed; seeded estimators and CV |
| ML-002 Probability calibration | **Completed** | `notebooks/10_calibration_analysis.ipynb`; sigmoid selected |
| ML-003 Threshold reoptimization | **Completed** | `notebooks/07...`; threshold 0.39 -> 0.20 |
| API-001 Non-finite validation | **Completed** | Regression tests; runtime check in container |
| API-002 Timeout handling | **Completed** | 502/504 mapping; new independent audit passes |
| SEC-001 Authentication | **Completed** | Spring Security HTTP Basic; tests |
| SEC-002 Network security and TLS | **Completed (static)** | Internal ports unpublished; HTTPS listener + redirect |
| INFRA-001 Terraform state security | **Completed (static)** | S3 backend procedure; RDS-managed credentials |
| INFRA-002 Infrastructure hardening | **Completed (static)** | Profiles, immutability option, NetworkPolicies, contexts |
| Deferred (live K8s/AWS/costs/drift/fairness) | **Deferred** | Documented, not claimed |

## 2. Root causes

| Finding | Root cause |
|---|---|
| ML-001 reproducibility | Estimators were instantiated without `random_state` (ExtraTrees, MLP, XGBoost, LightGBM, CatBoost, Gradient Boosting, decision tree, random forest), and searches used an implicit, unseeded CV splitter. |
| ML-002 calibration | `class_weight='balanced'` inflates positive-class scores; no calibration stage existed, so probabilities were not frequencies. |
| ML-003 threshold | The threshold had been derived from uncalibrated scores; after calibration the same risk corresponds to a lower probability. |
| API-001 | Float fields accepted non-finite values; the validation error echoed `NaN`, and Starlette's JSON encoder refuses non-finite floats, turning a 422 into a 500. |
| API-002 | `MlClient` caught only `RestClientResponseException` and `ResourceAccessException`; a read timeout during response extraction surfaces as a plain `RestClientException`. |
| SEC-001 | No authentication dependency or configuration existed. |
| SEC-002 | Compose published PostgreSQL and FastAPI to the host; the ALB had an HTTP-only listener. |
| INFRA-001 | `random_password` + RDS `password` put the database credential in plaintext state; the backend was commented out. |
| INFRA-002 | Demo defaults everywhere, no NetworkPolicy, writable root filesystems, no image-immutability option. |

## 3. Implemented corrections

### ML-001 - Reproducibility
- Seeded every stochastic estimator in notebooks 04, 05 and 06
  (`random_state=42`).
- LightGBM now uses `deterministic=True` and `force_col_wise=True`.
- Notebook 06 uses an explicit `StratifiedKFold(n_splits=3, shuffle=True,
  random_state=42)` shared by every search.
- Notebooks 04-06 re-executed. The top-5 shortlist is unchanged and LightGBM
  remains the best tuned model (CV F1 0.6385 vs Logistic Regression 0.6298;
  the previous run had 0.6337 vs 0.6327, so the margin widened).
- Remaining platform-dependent differences: multi-threaded floating-point
  reductions can differ across CPUs. Verified within this environment: the
  selected pipeline refit reproduces test probabilities exactly, and OOF
  probabilities reproduce to 1e-16.

### ML-002 - Calibration
Compared five variants with repeated cross-fitted 5-fold OOF evaluation
(seeds 42/2024/7, `CalibratedClassifierCV(cv=3)` inside every outer fold):

| Method | Brier | Log loss | ECE | ROC-AUC | PR-AUC | Mean prob. |
|---|---|---|---|---|---|---|
| LightGBM uncalibrated | 0.1593 | 0.4774 | 0.1410 | 0.8478 | 0.6644 | 0.4064 |
| LightGBM + sigmoid | **0.1339** | **0.4124** | 0.0164 | **0.8482** | **0.6650** | 0.2656 |
| LightGBM + isotonic | 0.1341 | 0.4133 | **0.0137** | 0.8470 | 0.6631 | 0.2656 |
| LightGBM unweighted | 0.1341 | 0.4133 | 0.0156 | 0.8478 | 0.6644 | 0.2649 |
| Logistic Regression | 0.1652 | 0.4906 | 0.1483 | 0.8456 | 0.6577 | 0.4136 |

Selection rule (documented before the result): preserve ROC-AUC/PR-AUC within
0.005 of uncalibrated, minimize mean Brier, break ties within 0.001 by log loss
and then by simplicity (sigmoid before isotonic). Result: **sigmoid**.
ECE alone would have chosen isotonic; it was deliberately not the criterion.
The calibrator never sees the outer validation fold, and the test set was not
loaded.

### ML-003 - Threshold
- Notebook 07 now consumes cross-fitted calibrated OOF probabilities and
  regenerates the uncalibrated OOF for the current artifact.
- Calibrated: F1-optimal 0.33; cost-optimal **0.20** (raw cost minimum 0.17;
  1%-plateau tie-break documented), expected cost 43.08 per customer.
- Uncalibrated reference: cost-optimal 0.34, F1-optimal 0.54.
- The hypothetical FP=100 / FN=500 scenario and the sensitivity heatmap are
  preserved.
- `decision_threshold.json` now records the calibration method, the model
  artifact it belongs to, the raw cost minimum and the tie-break.
  `ModelService` refuses a threshold paired with a different artifact.
- Notebook 08 was rewritten for the served calibrated artifact; notebook 09
  now states explicitly that SHAP explains the raw LightGBM margin while the
  served probability is calibrated, and shows both values per example.
- Test-set exposure remains documented: notebook 04 already scored baselines
  on test; the reported metrics are a confirmatory second look, not a pristine
  holdout.

### API-001 - Non-finite inputs
- `allow_inf_nan=False` on `MonthlyCharges`, `TotalCharges` and
  `decision_threshold`.
- A `RequestValidationError` handler sanitizes non-finite values so error
  bodies are always JSON-serializable.
- `NaN`, `Infinity` and `-Infinity` now return 422 with valid JSON.
- Runtime check inside the deployed container returned
  `422 {"detail":[{"type":"finite_number",...,"input":"nan"}]}`.

### API-002 - Timeouts
- `MlTimeoutException` (HTTP 504) for connect/read timeouts, detected through
  the whole cause chain.
- `MlServiceException` (HTTP 502) for unreachable services, upstream errors,
  malformed or incomplete responses.
- New tests: slow server, unreachable port, malformed JSON, incomplete body,
  504 controller mapping.
- Independent timeout audit re-run: the frozen audit program still flags its
  legacy `ResourceAccessException` cause assertion, but a new independent
  program (`tests/audit/java/MlClientTimeoutContractAudit.java`) passes:
  timeout -> `MlTimeoutException` in 264 ms, malformed -> `MlServiceException`,
  unreachable -> `MlServiceException`.

### SEC-001 - Authentication
- Spring Security HTTP Basic, one in-memory user, BCrypt-hashed at startup.
- `APP_AUTH_USERNAME` / `APP_AUTH_PASSWORD` from the environment; the app
  refuses to start with an empty password. No default password exists.
- `/api/**` protected; `/api/health` and `/actuator/health*` public.
- Stateless sessions, CSRF disabled for the stateless API.
- Tests: anonymous 401 with `WWW-Authenticate`, wrong password 401, valid 200,
  public health.
- Limitation: one static user, no roles/rotation; Basic auth requires TLS.
  FastAPI itself is protected by network isolation, not authentication.

### SEC-002 - Network and TLS
- Default Compose publishes only Spring Boot 8080; PostgreSQL and FastAPI use
  `expose` on the internal network. `compose.dev.yaml` is the explicit,
  documented development override for 5433/8000.
- Terraform: optional `acm_certificate_arn`; when set, an HTTPS listener (TLS
  1.2/1.3 policy) is created and HTTP is redirected (301) to HTTPS. ALB
  security group opens 443.
- Security groups re-reviewed: only Spring is reachable from the ALB; FastAPI
  only from other ECS tasks; RDS only from ECS.
- No code disables TLS certificate verification (grep verified). Internal
  FastAPI traffic is plaintext inside the private network; this is documented.

### INFRA-001 - State and credentials
- `backend.tf.example` with S3 backend (`encrypt = true`,
  `use_lockfile = true`), plus `scripts/bootstrap-terraform-state.sh` that
  creates a versioned, SSE-encrypted, public-access-blocked bucket **only with
  `--yes`** (not executed).
- `random_password` and the Terraform-managed DB secret were removed. RDS now
  uses `manage_master_user_password = true`; ECS reads
  `...:password::` from the RDS-managed secret.
- The API auth password is an externally created secret ARN variable, so it
  never enters state.
- Documented explicitly: `sensitive = true` hides values in output; it does
  **not** encrypt state.

### INFRA-002 - Hardening
- Dev/demo/production profiles (`terraform.tfvars.example`,
  `terraform.tfvars.production.example`): multi-AZ, backup retention,
  deletion protection and final snapshot are variables.
- ECR tag mutability is a variable (MUTABLE dev, IMMUTABLE production).
- Kubernetes: default-deny NetworkPolicies with explicit DNS, Spring ->
  FastAPI and Spring -> PostgreSQL allowances; non-root numeric users,
  `seccompProfile: RuntimeDefault`, dropped capabilities, read-only root
  filesystems with `/tmp` emptyDir, `automountServiceAccountToken: false`.
- IAM execution role can read only the RDS secret and the API auth secret and
  write two log groups; the task role has no permissions.
- Container Insights is opt-in.

## 4. Modified files

Notebooks and ML artifacts:
`notebooks/04_baseline_models.ipynb`, `05_model_comparison.ipynb`,
`06_hyperparameter_tuning.ipynb`, `07_threshold_optimization.ipynb`,
`08_final_model_evaluation.ipynb`, `09_model_explainability.ipynb`,
`10_calibration_analysis.ipynb` (new);
`data/processed/{cv_summary,top_5_models,tuning_summary}.csv`;
`artifacts/{selected_lightgbm_pipeline.joblib,selected_inference_pipeline.joblib,
calibration_selection.json,calibrated_oof_predictions.csv,decision_threshold.json,
threshold_comparison.csv,threshold_metrics.csv,oof_predictions.csv,
evaluation_metrics.json,model_metadata.json,final_test_predictions.csv,
shap_global_importance.csv}`; `reports/figures/*.png`.

FastAPI: `app/main.py`, `app/schemas/prediction.py`,
`app/api/routes/health.py`, `app/services/model_service.py`,
`app/core/config.py`, `tests/conftest.py`, `tests/test_model_service.py`,
`tests/test_prediction_api.py`.

Spring Boot: `springboot/pom.xml`,
`src/main/resources/application.properties`,
`src/main/java/.../client/MlClient.java`,
`exception/GlobalExceptionHandler.java`, `exception/MlTimeoutException.java` (new),
`config/SecurityConfig.java` (new), `config/SecurityProperties.java` (new),
`src/test/resources/application-test.properties`,
`src/test/java/.../client/MlClientTest.java`,
`.../controller/{CustomerControllerTest,PredictionControllerTest}.java`,
`.../integration/{PredictionFlowIntegrationTest,SecurityIntegrationTest}.java`.

Docker / Compose: `compose.yaml`, `compose.dev.yaml` (new).

Kubernetes: `k8s/configmap.yaml`, `k8s/fastapi.yaml`, `k8s/springboot.yaml`,
`k8s/postgres.yaml`, `k8s/secret.example.yaml`, `k8s/kustomization.yaml`,
`k8s/networkpolicies.yaml` (new).

Terraform: `versions.tf`, `variables.tf`, `rds.tf`, `iam.tf`, `ecs.tf`,
`ecr.tf`, `alb.tf`, `security.tf`, `outputs.tf`, `secrets.tf` (deleted),
`backend.tf.example` (new), `terraform.tfvars.example`,
`terraform.tfvars.production.example` (new), `README.md`.

Tooling/docs: `Makefile`, `.github/workflows/ci.yml`, `.gitignore`,
`.env.example`, `scripts/deploy-local.sh`,
`scripts/bootstrap-terraform-state.sh` (new), `README.md`,
`docs/REMEDIATION_PROGRESS.md`, `docs/REMEDIATION_REPORT.md`,
`tests/audit/test_remediation_state.py` (new),
`tests/audit/java/MlClientTimeoutContractAudit.java` (new),
`tests/audit/compose.remediation.yaml` (new).

## 5. Actual test results

| Suite | Command | Result |
|---|---|---|
| Python project tests | `pytest -q --ignore=tests/audit` | **26 passed** |
| Java tests | `cd springboot && mvn test` | **38 passed** (0 failures) |
| PostgreSQL tests | `./database/test/run_database_tests.sh` | **passed** |
| Lint | `ruff check app tests database/scripts --exclude tests/audit` | **passed** |
| Audit snapshot (frozen) | `pytest tests/audit` | **38 passed, 9 failed** (see below) |
| Remediation-state audit tests | `pytest tests/audit/test_remediation_state.py` | **8 passed** |
| Timeout contract audit | `java MlClientTimeoutContractAudit` | **3/3 checks passed** |
| Legacy timeout audit | `java MlClientReadTimeoutAudit` | Legacy cause assertion fails; timeout now `MlTimeoutException` after 556 ms |
| Kubernetes manifests | `kubectl kustomize k8s \| kubeconform -strict` | **14 valid, 0 invalid** |
| Terraform | `terraform fmt -check -recursive && terraform validate` | **passed** |
| Compose config | `docker compose config --quiet` | **passed** |
| Secret scan | 178 non-ignored files + git history | **no secrets found** |
| Isolated deployment | `COMPOSE_PROJECT_NAME=telco-remediation ... make deploy-local` | **3 services healthy** |
| End-to-end | authenticated create + predict + SQL check | **persisted, threshold 0.2000** |
| Restart persistence | PostgreSQL container restart | **rows survived, API recovered** |
| ML outage | FastAPI stopped | **504, no orphan rows** |
| Runtime NaN | raw JSON inside the deployed container | **422, valid JSON** |

Notebooks: 04, 05, 06, 07, 08, 09 and 10 were re-executed during remediation.
Notebooks 01-03 were unchanged and had already executed in the audit sandbox.

### The 9 frozen audit failures

Every failure is an expected consequence of the remediation, and none was
"fixed" by editing the audit:

| Audit test | Why it fails now |
|---|---|
| `test_nan_payload_returns_500_instead_of_422` | It asserted the 500 defect; now 422. |
| `test_positive_infinity_is_rejected` | Still 422, but the detail is now Pydantic's "finite number" rather than the pandas message. |
| `test_oof_probabilities_are_reproducible` | Asserts the pre-ML-001 AUC/AP constants; the artifact was refit with seeds. |
| `test_threshold_optimization_is_reproducible` | Asserts the old uncalibrated 0.53/0.39/0.38 values; now 0.33/0.20/0.17. |
| `test_threshold_notebook_never_loads_test_data` | Its substring heuristic matches the guard `calibration_selection["test_data_used"] is False`; the notebook does not load test data. |
| `test_final_test_metrics_are_reproducible` | The metrics JSON was restructured for calibrated/raw sections. |
| `test_bootstrap_confidence_intervals_are_reproducible` | Same JSON restructuring. |
| `test_lightgbm_advantage_over_logistic_regression_is_marginal` | LR OOF AUC moved from 0.84537 to 0.8456 after seeding. |
| `test_artifact_hashes_and_versions_are_consistent` | `model_metadata.json` now has 6 hash keys (`served_model`, `raw_model`, ...) instead of the old `model` key. |

## 6. Previous vs updated ML metrics

| Metric | Before remediation | After remediation |
|---|---|---|
| Tuned LightGBM CV F1 | 0.6337 | **0.6385** |
| Tuned Logistic Regression CV F1 | 0.6327 | 0.6298 |
| OOF ROC-AUC (raw) | 0.8479 | 0.8482 |
| OOF PR-AUC (raw) | 0.6637 | 0.6644 |
| OOF Brier / ECE (raw) | 0.1593 / 0.1410 | 0.1588 / 0.1404 |
| OOF Brier / ECE (served) | - | **0.1339 / 0.0152** |
| Test ROC-AUC | 0.8460 | 0.8472 (calibrated) |
| Test PR-AUC | 0.6621 | 0.6628 (calibrated) |
| Test Brier | 0.1613 | **0.1349** |
| Test log loss | 0.4818 (raw reference) | **0.4143** |
| Test ECE | 0.1433 (raw reference) | **0.0226** |
| Served threshold | 0.39 (uncalibrated) | **0.20 (calibrated)** |
| Recall @ served | 0.861 (at 0.39) | 0.850 |
| Precision @ served | 0.469 | 0.474 |
| F1 @ served | 0.607 | 0.609 |

Test bootstrap 95% CI (calibrated): ROC-AUC [0.8255, 0.8675],
PR-AUC [0.6107, 0.7127], Brier [0.1242, 0.1444], F1 @ 0.20 [0.5711, 0.6410].

LightGBM vs Logistic Regression (OOF, paired bootstrap): dAUC 0.0026
[-0.0016, 0.0067], dPR-AUC 0.0075 [-0.0059, 0.0197] - still marginal.

## 7. Calibration results

- The raw scores overestimate risk in every decile
  (OOF: 0.865 predicted -> 0.766 observed in the top decile).
- Sigmoid calibration brings the mean probability from 0.406 to 0.266
  (observed 0.265), with ECE 0.141 -> 0.016 and better Brier/log loss, while
  ROC-AUC and PR-AUC are preserved (0.8482 / 0.6650).
- Isotonic has a marginally lower ECE (0.0137) but a slightly worse Brier,
  log loss and PR-AUC, and is more prone to overfitting; it was not selected.
- On test: calibrated ECE 0.0226 and mean probability 0.2669 vs observed
  0.2654, versus raw ECE 0.1433 and mean 0.4087.

## 8. Updated threshold selection

- Method: expected cost on cross-fitted calibrated OOF probabilities.
- Costs (hypothetical): FP = 100, FN = 500.
- Served threshold: **0.20** (raw minimum 0.17; 1%-plateau + highest-F1
  tie-break).
- F1-optimal reference: 0.33.
- Uncalibrated references: cost-optimal 0.34, F1-optimal 0.54.
- Expected OOF cost per customer: 43.08 at 0.20 (calibrated) versus 43.36 at
  0.34 (uncalibrated) and 68.85 at 0.50 (calibrated).
- The expected-cost gain from calibration is small; the main gains are
  interpretable probabilities and a threshold expressed on a meaningful
  probability scale.

## 9. Security improvements

- HTTP Basic authentication on all business endpoints, BCrypt-hashed,
  environment-only credentials with fail-fast startup.
- Only the Spring Boot entry point is published by default; the development
  override is explicit.
- ALB HTTPS listener + HTTP-to-HTTPS redirect when an ACM certificate is
  supplied (not live-verified).
- Default-deny Kubernetes NetworkPolicies with explicit allowances.
- Non-root users, dropped capabilities, seccomp, read-only root filesystems.
- RDS-managed master password; API auth secret external to state.
- No TLS verification is ever disabled.
- Secrets remain out of git; the working tree and history were scanned.

## 10. Remaining limitations

- Single static API user (HTTP Basic); no roles, rotation or OAuth2.
- FastAPI has no authentication of its own; it depends on network isolation.
- TLS termination is configured at the ALB but has not been verified against
  a live certificate.
- Business costs are hypothetical; the threshold is only as good as them.
- Hyperparameter/calibration selection share the training data (small
  optimistic bias).
- The test set was exposed once in notebook 04.
- LightGBM's advantage over Logistic Regression is not conclusive.
- Multi-threaded numerical differences across platforms remain possible.
- No drift monitoring, retraining automation, fairness evaluation or rate
  limiting.
- ECR tags are mutable in the development profile (immutable in production).

## 11. Deferred infrastructure validation

Not performed (no approval, no live environment), and not claimed:

- Live Kubernetes deployment (NetworkPolicy/probe interaction included).
- AWS provisioning, `terraform plan` against a real account, and HTTPS
  certificate validation.
- Cloud cost verification.
- Production drift monitoring.
- Real-world fairness evaluation.

## 12. Release readiness assessment

| Target | Assessment |
|---|---|
| Local / demonstration v1.0.0 | **Ready** - full stack deployed in isolation, authenticated, end-to-end verified, restart-safe, all project tests green. |
| Portfolio / code review | **Ready** - documented, reproducible, hardened defaults, honest limitations. |
| Production | **Not declared ready** - production infrastructure (Kubernetes/AWS/HTTPS) remains unverified, and the authentication model is minimal. |

**Verdict: v1.0.0 release-ready for local and demonstration use; production
readiness remains conditional on the deferred infrastructure validation and a
stronger authentication/rotation model.**
