# CI and branch protection

## Workflows

| Workflow | Trigger | Purpose |
|---|---|---|
| `.github/workflows/ci.yml` | push to `main`/`master`, pull request | Fast mandatory checks |
| `.github/workflows/ml-reproducibility.yml` | weekly schedule, manual dispatch | Full notebook re-execution and artifact comparison (up to 3 h) |

### `ci.yml` jobs

| Job (status check name) | What it runs |
|---|---|
| Python tests and lint | ruff (historical snapshot excluded), project tests, active remediation-state tests, ML quality gates, historical snapshot drift check |
| Java tests | `mvn test` (unit, web slice, H2 integration, security) |
| PostgreSQL integration tests | migrations + constraint tests against PostgreSQL 17 |
| Docker builds | FastAPI image, Spring Boot image, `docker compose config` |
| Compose integration | Builds and starts the full stack, checks health, 401/200 authentication and a persisted prediction, then tears it down |
| Terraform validation | `terraform fmt -check`, `init -backend=false`, `validate` |
| Kubernetes manifests | `kubectl kustomize` + kubeconform strict validation |

The expensive ML reproducibility run is deliberately **not** part of pull-request
CI.

## Local equivalents

```bash
make test               # Python + Java + PostgreSQL + active audit + quality gates
make lint
make validate           # test + lint + Compose/K8s/Terraform static checks + snapshot drift
make test-audit-history # historical snapshot signature check
make test-notebooks     # in-place notebook execution (developer tool)
```

## Branch protection (documented, not remotely verified)

GitHub branch protection cannot be configured or verified from this repository
without admin access. To block unsafe merges, an administrator should configure
the following for `main` (Settings -> Branches -> Branch protection rules):

Required status checks (must be up to date before merging):

- `Python tests and lint`
- `Java tests`
- `PostgreSQL integration tests`
- `Docker builds`
- `Compose integration`
- `Terraform validation`
- `Kubernetes manifests`

Recommended additional settings:

- Require a pull request before merging (at least 1 approving review).
- Dismiss stale pull request approvals when new commits are pushed.
- Require conversation resolution before merging.
- Require branches to be up to date before merging.
- Require linear history.
- Do not allow force pushes or deletions.
- Apply the rules to administrators as well.

**Not verified:** this project has no GitHub remote access in the current
environment, so neither CI execution nor branch protection has been checked
against GitHub. The workflow files were validated locally.
