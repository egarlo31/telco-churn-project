# Remediation checklist (v1.0.0)

Working checklist for resolving the independent audit findings.
Detailed results are collected in `docs/REMEDIATION_REPORT.md`.

- [x] **ML-001** Reproducibility: seeded stochastic estimators, explicit CV splits, LightGBM determinism, re-run and compare.
- [x] **ML-002** Calibration: compared uncalibrated / sigmoid / isotonic / unweighted LightGBM / logistic regression with leakage-safe cross-fitting; selected on training-only metrics (sigmoid).
- [x] **ML-003** Threshold reoptimization on calibrated OOF probabilities; threshold 0.20; metadata and evaluation artifacts updated.
- [x] **API-001** Reject NaN / +Inf / -Inf with a consistent, JSON-serializable 422 response.
- [x] **API-002** Map FastAPI timeouts/unavailability/malformed responses to 504/502.
- [x] **SEC-001** HTTP Basic authentication for customer and prediction endpoints.
- [x] **SEC-002** Network exposure and TLS configuration (internal-only by default; ALB HTTPS + redirect).
- [x] **INFRA-001** Encrypted remote Terraform state procedure and RDS-managed credentials.
- [x] **INFRA-002** Infrastructure hardening (RDS profiles, image immutability option, NetworkPolicies, security contexts, IAM, secrets, logging).
- [x] **Final verification** Notebooks, Python/Java/PostgreSQL tests, audit tests, isolated Compose deployment, static K8s and Terraform validation, secret review.

Deferred and explicitly not claimed as verified: live Kubernetes deployment,
live AWS deployment, cloud cost verification, drift monitoring, fairness
evaluation.
