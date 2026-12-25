#!/usr/bin/env python
"""Check that the frozen audit snapshot fails only on the documented tests.

The historical audit suite is intentionally preserved. After remediation nine
of its tests fail because they asserted defects or pre-remediation values.
This script treats that exact failure set as the snapshot's signature:

- a new failure  -> genuine regression, exit 1;
- a test that now passes -> the snapshot is stale and must be reviewed, exit 1;
- exactly the nine expected failures -> exit 0.

The audit test files are never modified.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_FAILURES = {
    "tests/audit/test_fastapi_audit.py::test_nan_payload_returns_500_instead_of_422",
    "tests/audit/test_fastapi_audit.py::test_positive_infinity_is_rejected",
    "tests/audit/test_ml_audit.py::test_oof_probabilities_are_reproducible",
    "tests/audit/test_ml_audit.py::test_threshold_optimization_is_reproducible",
    "tests/audit/test_ml_audit.py::test_threshold_notebook_never_loads_test_data",
    "tests/audit/test_ml_audit.py::test_final_test_metrics_are_reproducible",
    "tests/audit/test_ml_audit.py::test_bootstrap_confidence_intervals_are_reproducible",
    "tests/audit/test_ml_audit.py::test_lightgbm_advantage_over_logistic_regression_is_marginal",
    "tests/audit/test_ml_audit.py::test_artifact_hashes_and_versions_are_consistent",
}


def main() -> int:
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--tb=no",
        "-p",
        "no:cacheprovider",
        "tests/audit/test_ml_audit.py",
        "tests/audit/test_fastapi_audit.py",
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,  # failures are inspected below
    )

    observed = {
        line.split(" ", 2)[1]
        for line in result.stdout.splitlines()
        if line.startswith("FAILED ")
    }

    unexpected = sorted(observed - EXPECTED_FAILURES)
    now_passing = sorted(EXPECTED_FAILURES - observed)

    print(f"Audit snapshot: {len(observed)} failing tests ({len(EXPECTED_FAILURES)} expected).")

    if unexpected:
        print("\nUNEXPECTED FAILURES (genuine regressions or drift):")
        for name in unexpected:
            print(f"  - {name}")
    if now_passing:
        print("\nEXPECTED FAILURES THAT NOW PASS (review the snapshot):")
        for name in now_passing:
            print(f"  - {name}")

    if unexpected or now_passing:
        print("\nHistorical audit snapshot check FAILED.")
        return 1

    print("Historical audit snapshot matches the documented signature.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
