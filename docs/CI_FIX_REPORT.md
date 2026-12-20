# CI fix report

Scope: the two failing GitHub Actions jobs from run
[50561104627](https://github.com/egarlo31/telco-churn-project/actions/runs/50561104627)
(branch `feature/project-completion`). Logs were retrieved with
`gh run view 50561104627 --log-failed`.

## 1. Python tests and lint

### Observed failure (actual log)

```
tests/quality/test_ml_quality_gates.py:326: AssertionError
E  AssertionError: assert '3.12.13' == '3.12.16'
FAILED tests/quality/test_ml_quality_gates.py::test_model_artifact_integrity
1 failed, 12 passed
```

### Root cause

`test_model_artifact_integrity` required an exact Python version match
between the training environment recorded in `artifacts/model_metadata.json`
(3.12.13) and the CI interpreter (3.12.16). Patch releases of the same CPython
minor series are binary-compatible, so the assertion was too strict rather
than the artifact being wrong.

### Correction

New module `app/core/version_compat.py`:

- `parse_major_minor(version)` -> `(major, minor)`, ignoring patch and
  pre-release suffixes.
- `is_python_version_compatible(recorded, runtime)` -> true only when
  major.minor match.

Policy:

| Component | Policy | Rationale |
|---|---|---|
| Python | major.minor must match; patch may differ | CPython guarantees compatibility within a minor series; patch releases are bug/security fixes |
| scikit-learn | exact | Estimator internals and pickles can change between patches |
| LightGBM | exact | C library/serialization behavior can change between patches |

The quality gate now uses the compatibility helper. The exact training
version is still stored in `artifacts/model_metadata.json`
(`"python": "3.12.13"`) and is asserted unchanged by
`tests/test_version_compat.py`. SHA-256 checks and the exact scikit-learn and
LightGBM assertions are untouched.

### Regression tests

`tests/test_version_compat.py` (14 cases): exact, patch update (3.12.13 vs
3.12.16), older patch, pre-release, short form; minor/major/older-minor
mismatches; malformed versions; and the exact training version in metadata.

### Other version assertions reviewed

- `tests/audit/test_ml_audit.py::test_artifact_hashes_and_versions_are_consistent`
  has the same exact-Python comparison, but it is part of the frozen historical
  snapshot and is one of the nine documented expected failures. It was not
  modified (audit preservation rule).
- No other active test compares Python versions. pandas/numpy versions are
  recorded but not asserted; they are pinned in `requirements.txt`.

## 2. Kubernetes manifests

### Observed failure (actual log)

```
/tmp/rendered.yaml - failed validation: lstat /tmp/rendered.yaml: no such file or directory
Summary: 1 resource found in 1 file - Valid: 0, Invalid: 0, Errors: 1, Skipped: 0
```

### Root cause

The rendered manifest was written to the runner's `/tmp`, but the
`docker://ghcr.io/yannh/kubeconform` step runs inside a container where only the
workspace is mounted (`/github/workspace`). The file simply did not exist inside
the container. The manifests themselves were valid.

### Correction

`.github/workflows/ci.yml` now writes `rendered-k8s.yaml` inside the workspace
and passes a relative path, plus an `if: always()` cleanup step.

### Evidence the fix works

Simulated the exact action mount locally with the same image:

```bash
kubectl kustomize k8s > rendered-k8s.yaml
docker run --rm -v "$PWD:/github/workspace" -w /github/workspace \
  ghcr.io/yannh/kubeconform:latest -strict -summary rendered-k8s.yaml
# Summary: 14 resources found in 1 file - Valid: 14, Invalid: 0, Errors: 0
```

The remote workflow was not re-run: pushing is prohibited in this session.

## 3. Latent CI defect found during the review

`scripts/check_audit_snapshot.py` invoked `.venv/bin/python`, which does not
exist on a GitHub runner (it was skipped in the failed run because an earlier
step failed). It now uses `sys.executable`, so it works both locally and in CI.

## 4. Verification

| Check | Result |
|---|---|
| `pytest tests/test_version_compat.py tests/quality` | **27 passed** |
| `make validate` | **exit 0** |
| Python project tests | 51 passed |
| Active audit-state tests | 8 passed |
| ML quality gates | 13 passed |
| Java tests | 38 passed |
| PostgreSQL tests | passed |
| Kubernetes manifests (kubeconform, same container image/mount) | 14 valid |
| Terraform validate | passed |
| Historical snapshot signature | 9 failing tests (9 expected) |

## 5. Limitations

- The corrected workflow has not been executed on GitHub (no push allowed).
- The Python policy was unit-tested with the CI version string (3.12.16), but
  that interpreter is not installed locally.
- The K8s fix was reproduced with the same container image and mount
  semantics, not by a remote run.
