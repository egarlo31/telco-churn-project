# CI and branch protection

## Workflows

| Workflow | Trigger | Purpose |
|---|---|---|
| `.github/workflows/ci.yml` | push to `main`/`master`, pull request | Mandatory checks |
| `.github/workflows/ml-reproducibility.yml` | weekly schedule, manual dispatch | Full notebook re-execution and artifact comparison (up to 3 h) |

### `ci.yml` jobs

| Job (status check name) | What it runs |
|---|---|
| Python tests and lint | ruff (historical snapshot excluded), project tests, active remediation-state tests, ML quality gates, historical snapshot drift check |
| Java tests | `mvn test` (unit, web slice, H2 integration, security) |
| Frontend tests and build | `npm run lint`, `npm run typecheck`, `npm test` (Vitest), `npm run build` |
| PostgreSQL integration tests | migrations + constraint tests against PostgreSQL 17 |
| Docker builds | FastAPI, Spring Boot and frontend images; `docker compose config` |
| Compose integration | Builds and starts all four services, checks health, 401/200 authentication, a persisted prediction, then runs the Playwright browser suite against the live stack |
| Terraform validation | `terraform fmt -check`, `init -backend=false`, `validate` |
| Kubernetes manifests | `kubectl kustomize` + kubeconform strict validation |

The expensive ML reproducibility run is deliberately **not** part of pull-request
CI; it runs weekly and on demand.

## Local equivalents

Prerequisites: `.venv` with `requirements-dev.txt`, Node.js 22+, Maven/JDK 21,
Docker (daemon for E2E), and `kubectl`/`terraform`/`kubeconform` (or binaries in
`.tools/`).

```bash
make test               # Python + Java + PostgreSQL + active audit + ML gates + frontend unit
make lint               # ruff + eslint
make validate           # comprehensive: test, lint, frontend typecheck/build, static infra,
                        # audit snapshot signature, and the Playwright E2E deployment
make validate-fast      # same without the Playwright E2E deployment
make test-e2e           # isolated Compose stack + Playwright only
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
- `Frontend tests and build`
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
