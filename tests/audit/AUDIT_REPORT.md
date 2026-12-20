# Independent Audit Report - Telco Churn Project

Auditor role: independent Senior AI / ML / Software / QA / Security / MLOps review.
Date: 2026-12-19.
Scope: the working tree at `/Users/emiliogarcialopez/projectGitHub/telco-churn-project`
(43 tracked files + 72 modified/untracked entries, nothing committed by this audit).

No production source code, notebook, artifact or database was modified. All
independent tests live under `tests/audit/` and all deployment checks used an
isolated Compose project (`telco-audit`, ports 15433/18000/18080) that was
destroyed after use.

---

## 1. Executive summary

The project genuinely works. The reported ML metrics reproduce
almost exactly (OOF ROC-AUC 0.8479456, PR-AUC 0.6637313, test ROC-AUC 0.8460,
PR-AUC 0.6621, bootstrap intervals, SHAP importances), the split is exactly
reproducible from the raw data, no preprocessing leakage was found, all nine
notebooks re-execute in a sandbox, all 16 original Python tests and 29 Java
tests pass, the PostgreSQL constraints behave correctly, and a clean isolated
Docker Compose deployment builds, becomes healthy and completes the full
Spring Boot -> FastAPI -> PostgreSQL prediction flow.

Two significant weaknesses and several moderate ones remain:

- the APIs are unauthenticated and served over plain HTTP;
- the churn "probabilities" are strongly miscalibrated (OOF ECE 0.141,
  mean predicted 40.6% vs 26.5% observed) because of `class_weight='balanced'`;
- a raw JSON `NaN` in a float field returns HTTP 500 instead of 422;
- a FastAPI read timeout escapes as a generic `RestClientException`
  (HTTP 500) instead of the intended 502;
- notebook 05/06 results are not fully reproducible because several
  estimators are instantiated without `random_state`.

The AWS and Kubernetes paths are statically valid but were never deployed in
this environment, so their runtime correctness is unverified.

**Final verdict: CONDITIONAL PASS** (details in section 10).

---

## 2. Independently verified claims

| Claim | How it was verified | Result |
|---|---|---|
| Raw dataset: 7,043 x 21, unique IDs, no duplicate rows, 26.5% churn | Loaded the CSV and asserted counts | Confirmed |
| 11 blank `TotalCharges` belong to `tenure = 0` customers | Coerced to numeric and grouped | Confirmed |
| 80/20 stratified split with `random_state=42` | Reconstructed `train_test_split` from raw data including `customerID` and compared with `data/processed/splits/*.csv` | Exact frame equality; 5,634 / 1,409; customer IDs disjoint; union = 7,043 |
| No preprocessing leakage | Compared the saved scaler means with train-only imputed means and with full-data means | Exact match to train (max diff 0.0); full-data means differ by up to 19.6 |
| One-hot categories learned from train only | Compared encoder categories to train uniques | No extra/missing category |
| CV methodology (notebooks 04-06) | Read every `cross_validate`/`cross_val_predict`/search call | Pipelines are evaluated on raw `X_train`; `clone()` refits preprocessing per fold; 05 uses `clone(preprocessor)` for its check |
| OOF probabilities | Recomputed 5-fold `cross_val_predict` on the full pipeline | Max abs diff 1.1e-16; AUC/PR-AUC identical to 16 digits |
| F1-optimal threshold 0.53 | Recomputed the sweep | Confirmed |
| Cost-optimal threshold 0.39 | Recomputed with FP=100 / FN=500 and the documented 1%-plateau tie-break | Confirmed (exact minimum is 0.38, see L-1) |
| Expected costs ($46.59 at 0.5, $43.29 at 0.39) | Recomputed | Confirmed |
| Costs are labelled hypothetical | Inspected notebook 07 and `artifacts/decision_threshold.json` | `costs_are_hypothetical: true` |
| Notebook 07 never loads test data | Scanned code cells and ran `tests/audit/test_ml_audit.py::test_threshold_notebook_never_loads_test_data` | Confirmed |
| Test metrics and bootstrap CIs | Recomputed from the pipeline and from saved predictions | Metrics match `evaluation_metrics.json`; bootstrap CIs match at 1e-9 |
| LightGBM vs LR comparison | Recomputed LR OOF with the tuned params | LR 0.84537 / 0.65685 / 0.62802; LightGBM 0.84795 / 0.66373 / 0.63307; deltas are small |
| SHAP correctness | Recomputed TreeSHAP for all 1,409 test rows | Additivity error 6.7e-15; sigmoid matches `predict_proba`; grouped importance matches the export to 8.5e-17; Month-to-month SHAP +0.686 vs Two year -0.685 |
| Artifact metadata | Recomputed SHA-256 of model/threshold/splits and compared versions | All four hashes match; versions match the environment |
| FastAPI prediction correctness | Compared `/predict` with the raw pipeline | Identical probability; key order irrelevant; threshold applied consistently |
| FastAPI validation | 11 invalid payload variants | All rejected with 422 |
| Spring Boot test suite | `mvn test` | 29 passed |
| Spring CRUD / errors | HTTP against the isolated stack | Create 201, duplicate 409, get 200, list 200, unknown 404, update 200 + persisted, invalid 400 with `fieldErrors` |
| Spring -> FastAPI -> PostgreSQL flow | HTTP + SQL in the isolated stack | Request and prediction persisted, FK valid, threshold 0.3900 stored |
| ML outage behaviour | Stopped FastAPI in the isolated stack | 502 returned; no orphan `prediction_requests`; recovery after restart (201) |
| Persistence after restart | Restarted the isolated PostgreSQL container | Rows survived; API recovered |
| DB outage behaviour | Stopped PostgreSQL | 500 with a generic body (no JDBC/Hibernate details); recovery after restart |
| Delete cascade | Deleted a customer with a prediction over HTTP | 204; requests and predictions removed |
| JPA <-> PostgreSQL compatibility | `ddl-auto=validate` startup against real PostgreSQL 17 | Flyway applied 2 migrations, Hibernate validated, app healthy |
| PostgreSQL constraints | `database/test/run_database_tests.py` + manual SQL | CHECKs, FKs, cascade, identity, rollback and duplicate PK all verified |
| Dataset loader | Ran it against a fresh `loader_test` database | 7,043 rows loaded; 11 blanks imputed to 0; second run refused |
| Docker images | Inspected running images | Non-root (10001/10002), no `.env`/keys, runtime package versions equal the pins |
| Clean deployment | `docker compose -p telco-audit ... up -d --build` in isolation | All three services healthy; dependency order respected |
| Kubernetes manifests | `kubectl kustomize` + kubeconform | 8/8 resources valid |
| Terraform | `terraform fmt -check` + `terraform validate` | Passed |
| CI workflow | YAML parse + manual review | Parses; no deployment job |
| No secrets committed | Scanned all 159 non-ignored files and git history | No credential found; `.env`, `k8s/secret.yaml`, tfvars and state are ignored |
| Notebooks execute | Re-ran all nine in a sandbox copy | 9/9 executed successfully |

---

## 3. Claims that could not be verified

1. **AWS deployment.** No AWS resources were created (no credentials were used
   and no approval was given). `terraform plan` was not run against a real
   account; only `fmt` and `validate` were executed. Provider-specific
   behaviour (RDS engine version `"17"`, Cloud Map resolution, ECS service
   convergence) is unverified.
2. **Kubernetes deployment.** No cluster is available. Manifests were rendered
   and schema-validated only.
3. **GitHub Actions execution.** The workflow parses and was reviewed, but it
   was not executed on GitHub.
4. **Cloud cost estimate.** The README's ~$45-50/month is a plausible estimate,
   not billing data.
5. **Real-world model performance, drift and fairness.** The public dataset
   is static; no production traffic or protected-group fairness analysis exists.
6. **`make deploy-local` exactly as written.** It would collide with the
   already-running development stack (ports 5433/8000/8080), so the identical
   Compose stack was verified under an isolated project name instead.
7. **`scripts/deploy-aws.sh`, `destroy-aws.sh`, `deploy-k8s.sh` end to end.**
   Only `bash -n` syntax checks and code review were possible.
8. **Original notebook 06 outputs.** A fresh run does not reproduce the stored
   Gradient Boosting tuning row (see M-3).

---

## 4. Actual test results

| Suite | Command | Result |
|---|---|---|
| Existing Python tests | `pytest tests/test_model_service.py tests/test_prediction_api.py -q` | **16 passed** |
| Independent audit tests | `pytest tests/audit -q` | **39 passed** |
| Java tests | `cd springboot && mvn test` | **29 passed** (0 failures/errors) |
| PostgreSQL constraint tests | `./database/test/run_database_tests.sh` | **passed** |
| HTTP audit of isolated stack | `./tests/audit/run_http_audit.sh` | **25 passed, 0 failed** |
| Notebook re-execution | `./tests/audit/run_notebook_reproducibility.sh` | **9/9 executed** |
| Kubernetes schema validation | `kubectl kustomize k8s \| kubeconform -strict` | **8 valid, 0 invalid** |
| Terraform validation | `terraform fmt -check && terraform validate` | **passed** |
| Read-timeout audit | `tests/audit/java/MlClientReadTimeoutAudit.java` | **FAILED**: timeout surfaced as `RestClientException` |

Sandbox artifact comparison after re-running all notebooks:

- identical: train/test splits, column audit, top-5 models, OOF predictions,
  threshold sweep, final test predictions, SHAP importance, threshold/metrics/
  metadata JSON (excluding timestamps and hashes), 13 of 15 figures;
- different: `cv_summary.csv` (58 numeric cells, max abs 0.0123) and
  `tuning_summary.csv` (Gradient Boosting best params and F1 0.5954 -> 0.5895);
- 2 figures (`09_shap_beeswarm.png`, `09_shap_dependence.png`) are not
  byte-reproducible.

---

## 5. Findings

### CRITICAL

None.

### HIGH

**H-1. Unauthenticated APIs and cleartext transport**
- Evidence: no authentication/authorization anywhere (`springboot/pom.xml` has
  no security starter; `app/` has no auth), customer PII and prediction
  endpoints are open, `compose.yaml:10-11,33-34,61-62` publishes PostgreSQL,
  FastAPI and Spring Boot on the host, and the AWS listener is HTTP-only
  (`infra/terraform/alb.tf:28-29`).
- Impact: any client that can reach the port can read/modify customer records
  and consume ML inference. This is explicitly acknowledged in `README.md`
  ("No authentication/authorization"), but it blocks any shared deployment.
- Recommendation: add authentication (API key/OAuth2/mTLS), TLS termination,
  and stop publishing FastAPI/PostgreSQL ports outside the Compose network.

**H-2. Churn probabilities are systematically miscalibrated**
- Evidence: mean OOF probability 0.4059 vs observed churn rate 0.2654
  (ECE 0.1406); test mean 0.4092 vs 0.2654 (ECE 0.1437); every decile
  over-predicts (e.g. 0.865 predicted -> 0.766 observed). Cause: the selected
  LightGBM uses `class_weight='balanced'` (`artifacts/model_metadata.json:7`)
  and no calibration step exists in the pipeline.
- Impact: `churn_probability` is returned by the API and persisted in
  `predictions.churn_probability`; business users will read it as a real
  probability. The binary decision is still consistent because the threshold
  was optimized on the same inflated scale, but any recalibration or change of
  class weights invalidates the 0.39 threshold.
- Recommendation: wrap the classifier in `CalibratedClassifierCV` (isotonic or
  sigmoid) inside cross-validation, then re-derive the threshold; or explicitly
  return a ranking score and expose only the decision.

### MEDIUM

**M-1. Non-finite JSON values produce HTTP 500 instead of 422**
- Files: `app/schemas/prediction.py:40,58-59` (floats accept non-finite values),
  `app/main.py:59-70` (generic handler), no `RequestValidationError` handler.
- Evidence: raw `"MonthlyCharges": NaN`, `"TotalCharges": NaN`,
  `"tenure": NaN` and `"MonthlyCharges": -Infinity` all return
  `500 {"detail":"Internal server error."}`. Pydantic rejects the value, but the
  default handler echoes it and Starlette's JSON encoder refuses NaN.
- Recommendation: use `FiniteFloat` / `Field(allow_inf_nan=False)` and add a
  `RequestValidationError` handler that sanitizes the `input` context. Covered
  by `tests/audit/test_fastapi_audit.py::test_nan_payload_returns_500_instead_of_422`.

**M-2. ML read timeout is not translated to 502**
- File: `springboot/src/main/java/com/telcochurn/app/client/MlClient.java:43,50`
  only catches `RestClientResponseException` and `ResourceAccessException`.
- Evidence: `tests/audit/java/MlClientReadTimeoutAudit.java` (500 ms read
  timeout, 3 s server) aborts after 557 ms but throws
  `org.springframework.web.client.RestClientException` with root cause
  `SocketTimeoutException`, so the global handler returns 500, not 502.
- Recommendation: add a final `catch (RestClientException)` that wraps into
  `MlServiceException`, and a regression test with a slow local server.

**M-3. Model comparison and tuning are not fully reproducible**
- Files: `notebooks/05_model_comparison.ipynb` (`ExtraTreesClassifier()`,
  `MLPClassifier()`, `XGBClassifier()`, `LGBMClassifier()`,
  `CatBoostClassifier()` without `random_state`), and
  `notebooks/06_hyperparameter_tuning.ipynb` (`GradientBoostingClassifier()`
  with `subsample < 1` and no seed).
- Evidence: a sandbox re-run changed 58 cells of `cv_summary.csv` (max 0.0123)
  and changed the Gradient Boosting tuning result. Two identical
  `RandomizedSearchCV` runs in this audit produced the same best parameters but
  different best scores (0.5867 vs 0.5925).
- Impact: the shortlist and tuned model are not guaranteed to be the same on a
  different day. In this audit the top-5 list and the selected LightGBM
  configuration were unchanged, but that is luck rather than a guarantee.

**M-4. Terraform state contains the database password**
- Files: `infra/terraform/secrets.tf` (`random_password` + secret version),
  `infra/terraform/rds.tf` (`password = random_password.db.result`),
  `infra/terraform/versions.tf:16` (S3 backend commented out).
- Impact: local `terraform.tfstate` is plaintext and would leak the RDS password
  if copied or committed. It is gitignored, but not encrypted or access-controlled.
- Recommendation: use an encrypted remote backend with locking before any real deployment.

**M-5. RDS is configured for demo, not production**
- File: `infra/terraform/rds.tf:25-28` - `multi_az = false`,
  `backup_retention_period = 1`, `deletion_protection = false`,
  `skip_final_snapshot` defaults to true.
- Impact: an accidental destroy loses the database; a single AZ outage takes it down.
- Recommendation: parameterize with production defaults and document dev overrides.

**M-6. Internal services are reachable from the host; no Kubernetes NetworkPolicy**
- Evidence: `compose.yaml:10-11` (PostgreSQL 5433), `:33-34` (FastAPI 8000);
  `k8s/` contains no NetworkPolicy.
- Impact: combined with H-1 this exposes the database and inference service to
  anything on the host/network. Kubernetes already keeps them as ClusterIP, so
  this is a Compose-specific weakness, but the K8s manifests still lack
  network segmentation.
- Recommendation: remove the host port mappings for `db` and `fastapi` (use
  `expose`), and add default-deny NetworkPolicies.

**M-7. Mutable image tags and unpinned CI actions**
- Files: `Dockerfile:2`, `springboot/Dockerfile:6,20`,
  `k8s/fastapi.yaml:37`, `k8s/springboot.yaml:39`, `k8s/postgres.yaml:37`,
  `.github/workflows/ci.yml:20,21,36,37,64,74,87,88,102,103,109`.
- Impact: `latest`, `postgres:17` and action major tags can change silently.
- Recommendation: pin images by digest and actions by commit SHA (Dependabot can update them).

### LOW

**L-1. The exported "cost-optimal" threshold is a plateau tie-break, not the exact minimum**
- Files: `notebooks/07_threshold_optimization.ipynb` (near_optimal selection),
  `artifacts/decision_threshold.json`.
- Evidence: the exact minimum is 0.38 ($43.15), the exported value is 0.39
  ($43.29) because the rule picks the highest-F1 threshold within 1% of the
  minimum. The JSON does not record the raw minimum or the tie-break rule.
- Recommendation: export both values and the tie-break description.

**L-2. The selected LightGBM has `random_state=None`**
- Evidence: `artifacts/model_metadata.json`; however, refitting the pipeline reproduced
  the test probabilities exactly and OOF reproduced to 1e-16 in this environment.
- Recommendation: set an explicit seed for cross-platform reproducibility.

**L-3. Two SHAP figures are not byte-reproducible**
- `reports/figures/09_shap_beeswarm.png` and `09_shap_dependence.png` differ on re-run
  (the underlying SHAP values are identical). Low impact; regenerate in CI if needed.

**L-4. Spring readiness does not reflect FastAPI availability**
- File: `k8s/springboot.yaml:55-59`. Spring can be "ready" while `/api/predictions`
  returns 502. This is a deliberate trade-off in many systems (avoids cascading
  failure), but it should be documented.

**L-5. Positive infinity leaks an internal pandas message**
- File: `app/api/routes/prediction.py:32-40`. `Infinity` passes Pydantic (`inf >= 0`)
  then pandas raises, producing `422 {"detail":"Input X contains infinity..."}`.
  Fix together with M-1 by rejecting non-finite values at the schema.

**L-6. Legacy and generated files in the repository**
- Empty `test/` directory, legacy `src/__init__.py`, empty `app/models` and
  `app/repositories`; ~1.2 MB of artifacts and ~1 MB of figures are kept in the tree.
  Acceptable for a portfolio, but the empty scaffolding can be removed.

**L-7. The JPA entity generator would overwrite the hand-written entities**
- File: `database/scripts/generate_jpa_entity.py:276-298`. Running it in place
  regenerates field-only entities and would delete the accessors and factory methods.
  Recommendation: generate into a separate staging directory or document it as scaffolding.

**L-8. Missing threshold bundle silently falls back to 0.5**
- File: `app/services/model_service.py:49-58`. A warning is logged, but the service
  starts with a possibly wrong threshold. Recommendation: fail fast unless
  `DECISION_THRESHOLD` is explicitly set.

**L-9. Identical feature rows across train and test**
- 8 rows are identical between splits. They are different customers (IDs are disjoint),
  so this is not leakage, but it slightly inflates test optimism. Note only.

---

## 6. Reproduction steps

```bash
# 0. Environment (already present in this repo)
.venv/bin/pip install -r requirements-dev.txt

# 1. Existing + independent Python tests
.venv/bin/python -m pytest tests/test_model_service.py tests/test_prediction_api.py -q   # 16 passed
.venv/bin/python -m pytest tests/audit -q                                                # 39 passed

# 2. Java tests
cd springboot && mvn test && cd ..                                                       # 29 passed

# 3. Database constraint tests (temporary cluster)
./database/test/run_database_tests.sh                                                    # passed

# 4. Notebook reproducibility (sandbox copy, never touches the real artifacts)
./tests/audit/run_notebook_reproducibility.sh

# 5. Isolated end-to-end deployment (separate project, ports and volumes)
docker compose -p telco-audit -f compose.yaml -f tests/audit/compose.audit.yaml up -d --build
./tests/audit/run_http_audit.sh                                                          # 25 passed
docker compose -p telco-audit down -v

# 6. Static infrastructure validation
kubectl kustomize k8s | kubeconform -strict -summary
cd infra/terraform && terraform fmt -check -recursive && terraform init -backend=false && terraform validate

# 7. Timeout defect
cd springboot && mvn -q dependency:build-classpath -Dmdep.outputFile=/tmp/cp.txt -DincludeScope=test && cd ..
javac -cp "springboot/target/classes:$(cat /tmp/cp.txt)" -d /tmp/audit_java tests/audit/java/MlClientReadTimeoutAudit.java
java -cp "/tmp/audit_java:springboot/target/classes:$(cat /tmp/cp.txt)" MlClientReadTimeoutAudit
# FAIL: read timeout surfaced as RestClientException instead of MlServiceException

# 8. Non-finite input defect (in-process)
.venv/bin/python - <<'PY'
import json, sys; sys.path.insert(0, ".")
from fastapi.testclient import TestClient
from app.core.config import Settings
from app.main import create_app
from pathlib import Path
s = Settings(model_path=Path("artifacts/selected_lightgbm_pipeline.joblib"), decision_threshold=0.5)
base = {"gender":"Male","SeniorCitizen":0,"Partner":"Yes","Dependents":"Yes","tenure":72,
        "PhoneService":"Yes","MultipleLines":"Yes","InternetService":"Fiber optic",
        "OnlineSecurity":"Yes","OnlineBackup":"Yes","DeviceProtection":"Yes","TechSupport":"Yes",
        "StreamingTV":"Yes","StreamingMovies":"Yes","Contract":"Two year","PaperlessBilling":"Yes",
        "PaymentMethod":"Credit card (automatic)","MonthlyCharges":114.05,"TotalCharges":8468.2}
with TestClient(create_app(s), raise_server_exceptions=False) as c:
    r = c.post("/predict", content=json.dumps(base).replace("114.05", "NaN"),
               headers={"Content-Type": "application/json"})
    print(r.status_code, r.json())   # 500 {"detail": "Internal server error."}
PY
```

---

## 7. Recommended corrections (priority order)

1. **Security before any shared deployment**: authentication/authorization,
   HTTPS on the ALB, remove host port mappings for PostgreSQL/FastAPI, add
   NetworkPolicies, rate limiting.
2. **Calibration**: calibrate the classifier inside CV, re-optimize the threshold,
   and re-export metrics; or relabel the output as a risk score.
3. **Input robustness**: reject non-finite floats at the schema and sanitize
   validation error payloads (M-1, L-5).
4. **Timeout handling**: catch `RestClientException` in `MlClient` and add a
   slow-server regression test (M-2).
5. **Reproducibility**: seed every stochastic estimator and re-run notebooks 05-06
   (M-3, L-2).
6. **Infrastructure hardening**: encrypted remote Terraform state, RDS
   deletion protection/backups/multi-AZ for production, digest-pinned images,
   SHA-pinned actions (M-4, M-5, M-7).
7. **Threshold documentation**: export the exact cost minimum and the tie-break (L-1).

---

## 8. Deployment readiness assessment

| Target | Status | Rationale |
|---|---|---|
| Local (Docker Compose) | **READY** | Clean isolated build, healthy services, end-to-end prediction and restart persistence verified. |
| Local (bare metal / IDE) | **READY with prerequisites** | Requires PostgreSQL plus `DB_PASSWORD`; tests pass. |
| Kubernetes | **CONDITIONAL** | Manifests valid; never deployed. Needs digest pins, NetworkPolicy and a live-cluster smoke test. |
| AWS | **CONDITIONAL / NOT PRODUCTION-READY** | Terraform validates, but never planned/applied; needs TLS, auth, remote state, RDS hardening and a reviewed plan before approval. |
| Security posture | **NOT PRODUCTION-READY** | No auth, no TLS, open inference API, probabilities miscalibrated. |
| CI/CD | **READY for validation only** | Workflows validate/test/build; no automatic cloud deployment (by design). |

---

## 9. Positive observations

- The split and preprocessing are genuinely leakage-free and exactly reproducible.
- The threshold selection never touches the test set, and the test evaluation is a
  single locked pass.
- The test-set exposure from notebook 04 is disclosed rather than hidden.
- The LightGBM vs Logistic Regression comparison is reported honestly as marginal.
- SHAP values are mathematically correct and well presented.
- The pipeline is the single preprocessing source of truth, and the Java ML DTO,
  FastAPI schema and pipeline feature sets match exactly (verified programmatically).
- Persistence is transactional: no orphan requests when the ML service is down.
- Containers run as non-root with dropped capabilities; no secrets are committed.
- The database schema has proper FKs, cascades, CHECK constraints and indexes.

---

## 10. Final verdict

# CONDITIONAL PASS

The project is functionally sound and the overwhelming majority of the
previous agent's claims independently reproduce. The conditions below must be
met before it is called production-ready:

1. Add authentication/authorization and TLS, and stop exposing internal ports.
2. Calibrate the churn probabilities (or relabel them) and re-derive the threshold.
3. Fix the NaN 500 and the timeout 500-to-502 mapping, with regression tests.
4. Seed stochastic estimators and re-run notebooks 05-06 for reproducibility.
5. Move Terraform state to an encrypted remote backend and harden RDS settings.
6. Validate the Kubernetes and AWS paths in real environments (with explicit
   approval before creating billable resources).
