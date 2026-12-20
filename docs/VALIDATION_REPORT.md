# Validation report - Telco Churn v1.0.0

Final automated regression protection and release-preparation report.
Readiness is assessed for a **local and demonstration portfolio release**, not
for an enterprise production environment.

## 1. Validation architecture

Validation is layered so that cheap deterministic checks run first and
expensive statistical or deployment checks run last.

| Layer | Purpose | Command | Isolated? |
|---|---|---|---|
| L1 Static | Python lint, YAML/Compose parsing, Kustomize render, Kubernetes schema validation, Terraform format + validate | `make lint`, `make compose-validate`, `make k8s-validate`, `make terraform-validate` | Read-only |
| L2 Unit / slice | FastAPI service, Spring Boot controllers/services/security | `make test-python`, `make test-java` | In-process / H2 |
| L3 Artifact contracts | JSON schema versions, required fields, model/threshold pairing | part of `make test-python` | Read-only |
| L4 ML quality gates | Statistical regression alarms from persisted OOF predictions | `make test-quality` | Read-only |
| L5 Active audit state | Current-behavior checks added after remediation | `make test-active-audit` | Read-only |
| L6 Database integration | Migrations, constraints, FKs, cascade, identity on a throwaway PostgreSQL cluster | `make test-db` | Temporary cluster |
| L7 Historical snapshot | Frozen audit tests checked against their documented failure signature | `make test-audit-history` | Read-only |
| L8 Deployment integration | Full Compose stack, authentication, prediction, persistence | `make deploy-local` (isolated project/ports) | Separate project + volume |
| L9 ML reproducibility | Re-execute notebooks in a sandbox and compare artifacts with tolerances | `scripts/verify_ml_reproducibility.sh` (scheduled workflow) | Sandbox copy |

`make validate` runs L1-L7. L8 and L9 are separate because they need a Docker
daemon or a long-running job.

## 2. Active test suites

| Suite | Location | Tests | Runtime |
|---|---|---|---|
| Python project tests | `tests/test_model_service.py` (9), `tests/test_prediction_api.py` (17), `tests/test_artifact_contracts.py` (11) | **37** | ~1 s |
| ML quality gates | `tests/quality/test_ml_quality_gates.py` | **13** | ~12 s |
| Active remediation-state audit | `tests/audit/test_remediation_state.py` | **8** | <1 s |
| Java tests | `springboot/src/test/java` | **38** | ~40 s |
| PostgreSQL tests | `database/test/test_schema_constraints.sql` via `run_database_tests.sh` | constraint suite | ~5 s |
| Historical audit snapshot | `tests/audit/test_ml_audit.py`, `tests/audit/test_fastapi_audit.py` | 39 collected: 30 pass, 9 documented failures | ~16 s |
| Negative validation | `scripts/negative_validation.sh` | 7 injected defects | ~3 min |
| ML reproducibility | `scripts/verify_ml_reproducibility.sh` | full notebook suite + artifact comparison | up to 3 h |

Coverage is intentionally non-duplicated:

- project tests verify API/service/contract behavior;
- quality gates verify statistical and artifact properties from OOF data;
- the database suite verifies PostgreSQL-specific behavior that H2 cannot;
- the frozen audit snapshot is historical evidence, not an active gate;
- remediation-state tests cover the current behavior of items the snapshot
  described differently.

## 3. Model quality gates and rationale

Anchored on the 95% bootstrap interval of the accepted calibrated LightGBM
OOF predictions (training-only):

| Metric | Baseline | 95% CI | Gate | Rationale |
|---|---|---|---|---|
| ROC-AUC | 0.8483 | [0.8379, 0.8584] | >= 0.83 | Ranking quality; gate is below the CI lower bound, so a pass means statistically indistinguishable from the baseline |
| Average precision | 0.6641 | [0.6379, 0.6905] | >= 0.63 | Imbalance-aware ranking summary; same anchoring |
| Brier | 0.1339 | [0.1290, 0.1391] | <= 0.15 | Proper score combining calibration and sharpness; gate is above the CI upper bound |
| Log loss | 0.4122 | [0.3993, 0.4258] | <= 0.45 | Proper score that penalizes confident mistakes; above the CI upper bound |
| ECE (15 bins) | 0.0152 | [0.0147, 0.0291] | <= 0.05 | Human-readable calibration alarm; deliberately loose because it is a high-variance binned statistic and is never used for selection |

Additional automated gates:

- **Dataset schema**: exact raw columns, 7,043 rows, unique IDs, valid target.
- **Train/validation separation**: split reproduced from raw data; customer IDs
  disjoint; 5,634 / 1,409.
- **Leakage prevention**: preprocessor means equal train-only statistics;
  one-hot categories only from train; no test data in calibration/threshold
  code; `test_data_used` is false.
- **Estimator seeds**: every stochastic constructor in notebooks 04-06 has
  `random_state`; shuffled `StratifiedKFold` is seeded; no `random_state=None`
  in the served pipeline.
- **CV reproducibility**: two independent 5-fold OOF runs are identical
  (<= 1e-12) and match the persisted OOF (<= 1e-6).
- **Model artifact integrity**: hashes match metadata, 19 input features,
  45 encoded features, finite probabilities, installed versions match.
- **Model/threshold compatibility**: contract validation, pairing, calibration
  method agreement, `ModelService` threshold equals the artifact.
- **Prediction regression**: five golden training rows with expected
  probabilities (tolerance 1e-6).
- **Probability calibration**: ECE, Brier and mean-probability-vs-observed.
- **Training-serving consistency**: `ModelService` equals the direct pipeline
  (1e-12), feature order irrelevant, API schema equals pipeline features.

Floating-point comparisons always use tolerances; exact equality is never
required across hardware.

## 4. Artifact schema contracts

Implemented in `app/core/contracts.py` (Pydantic models, no schema framework).

| Artifact | Contract | Key required fields |
|---|---|---|
| `artifacts/decision_threshold.json` | `ThresholdConfig` | `schema_version`, `decision_threshold`, `model_artifact`, `calibration_method`, costs, `costs_are_hypothetical`, `threshold_tie_break`, `raw_cost_minimum_threshold` |
| `artifacts/model_metadata.json` | `ModelMetadata` | `schema_version`, `model_version`, `calibration_method`, `decision_threshold`, `feature_names`, `versions`, `sha256` |
| `artifacts/evaluation_metrics.json` | `EvaluationMetrics` | `schema_version`, `served_model_artifact`, `calibration_method`, `decision_threshold`, `calibrated` |
| `artifacts/calibration_selection.json` | `CalibrationSelection` | `schema_version`, `selected_method`, `test_data_used`, `n_train`, `metrics_by_method` |

- `SCHEMA_VERSION = 1`; readers reject any other version with an explicit
  error naming the version and the supported one.
- Missing fields, malformed JSON and missing files raise `ContractError`.
- `ensure_threshold_matches_model` refuses a threshold paired with another
  model; `ModelService` converts that into `ModelNotReadyError`.
- The three artifact-producing notebooks (`07`, `08`, `10`) now emit
  `schema_version` themselves, so the files are reproducible.
- 11 contract tests cover real artifacts, cross-artifact consistency, bad
  versions, missing fields, malformed JSON, missing files, out-of-range values
  and model mismatch.
- Version policy: increment `SCHEMA_VERSION` when a required field changes
  meaning or is removed; readers never silently ignore an unknown version.

## 5. Actual test results

Final `make validate` run: **exit code 0**.

| Check | Result |
|---|---|
| `ruff check app tests database/scripts --exclude tests/audit` | passed |
| Python project tests | **37 passed** |
| Java tests | **38 passed**, 0 failures |
| PostgreSQL schema/constraint tests | **passed** |
| Active remediation-state tests | **8 passed** |
| ML quality gates | **13 passed** |
| Kubernetes manifests | **14 valid, 0 invalid** |
| Terraform `fmt -check` + `validate` | **valid** |
| Docker Compose config | **valid** |
| Historical snapshot signature | **9 failing tests (9 expected)** |
| Secret scan (189 release files + history) | **no secrets found** |

Isolated deployment (separate Compose project, ports and volume, destroyed
afterwards):

| Check | Result |
|---|---|
| `make deploy-local` | 3 services healthy |
| `/api/health` | 200 |
| `/api/customers` anonymous / authenticated | 401 / 200 |
| Customer creation | 201 |
| Prediction | threshold 0.2000, model `lightgbm-sigmoid-calibrated-v1` |
| Database persistence | 1 request, 1 prediction |

ML reproducibility subset (notebooks 07-09 re-executed in a sandbox and
compared): every comparison passed - splits identical, OOF identical, all
calibration methods within tolerance, threshold 0.20 vs 0.20, test metrics and
SHAP importance identical on this machine.

## 6. Negative testing results

Each defect was injected into an isolated copy of the release payload
(`scripts/negative_validation.sh`); the original working tree was never
modified.

| Injected defect | Validator | Detection |
|---|---|---|
| Threshold `model_artifact` points to another model | `test_repository_artifact_and_threshold_pair_loads` | **DETECTED** ("belongs to" error) |
| `selected_inference_pipeline.joblib` replaced with garbage | `test_model_artifact_integrity` | **DETECTED** (unpickling error) |
| Golden probability shifted by +0.1 | `test_prediction_regression` | **DETECTED** (approx mismatch) |
| `Contract` schema loosened to `str` | `test_predict_rejects_invalid_category` | **DETECTED** (invalid category accepted) |
| Test auth password changed | `SecurityIntegrationTest#protectedEndpointAcceptsValidCredentials` | **DETECTED** (401 instead of 200) |
| Customer `churn` CHECK constraint removed | `database/test/run_database_tests.sh` | **DETECTED** ("churn CHECK was not enforced") |
| Invalid `nodePort` in the Spring Service | `kubectl kustomize` + kubeconform | **DETECTED** (schema error) |

Summary: **7 detected, 0 missed, 0 detected for the wrong reason.**

## 7. CI coverage

`.github/workflows/ci.yml` (push to main/master, pull requests):

| Job | Coverage |
|---|---|
| Python tests and lint | lint, 37 project tests, 8 active audit tests, 13 quality gates, snapshot signature check |
| Java tests | 38 tests including security |
| PostgreSQL integration tests | migrations and constraints against PostgreSQL 17 |
| Docker builds | both images + Compose configuration |
| Compose integration | full stack, health, auth 401/200, persisted prediction |
| Terraform validation | format, no-backend init, validate |
| Kubernetes manifests | Kustomize render + strict kubeconform |

`.github/workflows/ml-reproducibility.yml` runs the full notebook sandbox
comparison weekly and on manual dispatch. It is deliberately excluded from
pull-request CI because of its cost.

Fast PR checks are therefore separated from the expensive ML reproducibility
run.

**Verified locally:** every command used by these jobs was executed in this
environment with the results in section 5. **Not verified:** actual execution on
GitHub (no remote access here), branch protection, and the exact runner image
behavior.

## 8. Branch protection instructions

Documented in `docs/CI.md`. Required status checks for `main`:

- `Python tests and lint`
- `Java tests`
- `PostgreSQL integration tests`
- `Docker builds`
- `Compose integration`
- `Terraform validation`
- `Kubernetes manifests`

Recommended: require a pull request with at least one approval, dismiss stale
approvals, require conversation resolution, require branches to be up to date,
require linear history, block force pushes and deletions, and apply the rules to
administrators. Branch protection was **not** configured or verified (no GitHub
remote access).

## 9. Remaining limitations

- Live Kubernetes deployment, AWS provisioning, HTTPS on the ALB and cloud
  costs remain unverified; only static validation was performed.
- GitHub Actions execution and branch protection are documented, not verified.
- Single static HTTP Basic credential; no roles, rotation or OAuth2. FastAPI is
  protected only by network isolation.
- Business costs are hypothetical; the threshold is a documented 1%-plateau
  tie-break (0.20) rather than the raw cost minimum (0.17).
- Hyperparameter and calibration selection share the training data (small
  optimistic bias).
- The test set was exposed once in notebook 04; metrics are a confirmatory
  second look.
- LightGBM's advantage over Logistic Regression is small and not conclusive.
- Base images and GitHub Actions are pinned by tag, not digest/SHA.
- NetworkPolicy interaction with kubelet probes is unverified without a live
  cluster.
- The historical audit snapshot intentionally remains failing on nine tests;
  it is checked by signature rather than repaired.

## 10. Final release readiness verdict

# PASS for a local and demonstration portfolio release

Every Definition-of-Done item was executed successfully:

- `make test` passes (37 Python + 13 quality + 8 audit-state + 38 Java +
  PostgreSQL).
- `make validate` passes (including static Compose, Kubernetes and Terraform
  validation and the historical snapshot signature check).
- `make deploy-local` works in an isolated environment with authentication,
  prediction and persistence.
- Active regressions pass, quality gates pass, contracts are validated.
- Seven representative negative tests were all detected.
- CI workflows are configured and locally validated.
- README inaccuracies were corrected and limitations are documented.

**Production readiness is explicitly not claimed.** Kubernetes, AWS, live
HTTPS, remote CI execution and branch protection remain unverified, and the
authentication model is minimal. The v1.0.0 payload is not yet committed or
tagged (prohibited in this session); that administrative step remains with the
maintainer.
