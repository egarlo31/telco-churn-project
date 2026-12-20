#!/usr/bin/env bash
# Negative validation: inject representative defects into throwaway copies and
# verify that the corresponding validation actually fails.
#
# The real working tree is never modified. Each case gets its own copy of the
# release payload (tracked + non-ignored untracked files, never .env or secrets).
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-$ROOT_DIR/.venv/bin/python}"
KUBECTL="${KUBECTL:-kubectl}"
KUBECONFORM="${KUBECONFORM:-$ROOT_DIR/.tools/kubeconform}"
WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/telco-negative.XXXXXX")"

DETECTED=0
MISSED=0
DETECTED_OTHER=0

cleanup() {
    rm -rf "$WORK_DIR"
}
trap cleanup EXIT

copy_payload() {
    local name="$1"
    local destination="$WORK_DIR/$name"
    mkdir -p "$destination"
    {
        git -C "$ROOT_DIR" ls-files
        git -C "$ROOT_DIR" ls-files --others --exclude-standard
    } | sort -u | while IFS= read -r file; do
        [[ -e "$ROOT_DIR/$file" ]] || continue
        mkdir -p "$destination/$(dirname "$file")"
        cp -p "$ROOT_DIR/$file" "$destination/$file"
    done
    printf '%s\n' "$destination"
}

# expect_failure <name> <log> <expected pattern> <command...>
expect_failure() {
    local name="$1"
    local log="$2"
    local pattern="$3"
    shift 3

    if "$@" >"$log" 2>&1; then
        echo "MISSED   $name (validation passed unexpectedly)"
        MISSED=$((MISSED + 1))
        return
    fi

    if [[ -z "$pattern" ]] || grep -qiE "$pattern" "$log"; then
        echo "DETECTED $name (expected failure observed)"
        DETECTED=$((DETECTED + 1))
    else
        echo "DETECTED $name (failed, but not with the expected message)"
        DETECTED_OTHER=$((DETECTED_OTHER + 1))
    fi
}

echo "Negative validation workspace: $WORK_DIR"

# ---------------------------------------------------------------------------
# 1. Model / threshold mismatch
# ---------------------------------------------------------------------------
CASE="$(copy_payload threshold_mismatch)"
"$PYTHON" - "$CASE" <<'PY'
import json, sys
path = f"{sys.argv[1]}/artifacts/decision_threshold.json"
payload = json.load(open(path))
payload["model_artifact"] = "some-other-model.joblib"
open(path, "w").write(json.dumps(payload, indent=2) + "\n")
PY
expect_failure "model/threshold mismatch" "$WORK_DIR/threshold.log" "belongs to" \
    bash -c "cd '$CASE' && '$PYTHON' -m pytest -q tests/test_model_service.py::test_repository_artifact_and_threshold_pair_loads"

# ---------------------------------------------------------------------------
# 2. Invalid model artifact
# ---------------------------------------------------------------------------
CASE="$(copy_payload invalid_model)"
echo "this is not a joblib artifact" > "$CASE/artifacts/selected_inference_pipeline.joblib"
expect_failure "invalid model artifact" "$WORK_DIR/invalid_model.log" "" \
    bash -c "cd '$CASE' && '$PYTHON' -m pytest -q tests/quality/test_ml_quality_gates.py::test_model_artifact_integrity"

# ---------------------------------------------------------------------------
# 3. Incorrect prediction behavior
# ---------------------------------------------------------------------------
CASE="$(copy_payload wrong_prediction)"
"$PYTHON" - "$CASE" <<'PY'
import json, sys
path = f"{sys.argv[1]}/tests/quality/fixtures/prediction_reference.json"
payload = json.load(open(path))
payload["rows"][0]["expected_probability"] += 0.1
open(path, "w").write(json.dumps(payload, indent=2) + "\n")
PY
expect_failure "prediction regression" "$WORK_DIR/wrong_prediction.log" "" \
    bash -c "cd '$CASE' && '$PYTHON' -m pytest -q tests/quality/test_ml_quality_gates.py::test_prediction_regression"

# ---------------------------------------------------------------------------
# 4. Broken API validation (invalid category accepted)
# ---------------------------------------------------------------------------
CASE="$(copy_payload broken_validation)"
"$PYTHON" - "$CASE" <<'PY'
import sys
path = f"{sys.argv[1]}/app/schemas/prediction.py"
text = open(path).read()
old = 'Contract: Literal["Two year", "One year", "Month-to-month"]'
assert old in text
open(path, "w").write(text.replace(old, "Contract: str"))
PY
expect_failure "broken API validation" "$WORK_DIR/broken_validation.log" "" \
    bash -c "cd '$CASE' && '$PYTHON' -m pytest -q tests/test_prediction_api.py::test_predict_rejects_invalid_category"

# ---------------------------------------------------------------------------
# 5. Failed authentication
# ---------------------------------------------------------------------------
CASE="$(copy_payload broken_auth)"
"$PYTHON" - "$CASE" <<'PY'
import sys
path = f"{sys.argv[1]}/springboot/src/test/resources/application-test.properties"
text = open(path).read()
open(path, "w").write(text.replace("app.security.password=test-password", "app.security.password=wrong-password"))
PY
expect_failure "failed authentication" "$WORK_DIR/broken_auth.log" "" \
    bash -c "cd '$CASE/springboot' && mvn -q -Dtest='SecurityIntegrationTest#protectedEndpointAcceptsValidCredentials' test"

# ---------------------------------------------------------------------------
# 6. Invalid database constraint
# ---------------------------------------------------------------------------
CASE="$(copy_payload broken_constraint)"
"$PYTHON" - "$CASE" <<'PY'
import sys
path = f"{sys.argv[1]}/database/migrations/V1__create_core_schema.sql"
text = open(path).read()
old = """    churn VARCHAR(3)
        CONSTRAINT ck_customers_churn
        CHECK (churn IN ('Yes', 'No'))"""
assert old in text
open(path, "w").write(text.replace(old, "    churn VARCHAR(3)"))
PY
expect_failure "invalid database constraint" "$WORK_DIR/broken_constraint.log" "churn CHECK was not enforced" \
    bash -c "cd '$CASE' && ./database/test/run_database_tests.sh"

# ---------------------------------------------------------------------------
# 7. Invalid infrastructure configuration (Kubernetes schema)
# ---------------------------------------------------------------------------
CASE="$(copy_payload broken_k8s)"
"$PYTHON" - "$CASE" <<'PY'
import sys
path = f"{sys.argv[1]}/k8s/springboot.yaml"
text = open(path).read()
assert "nodePort: 30080" in text
open(path, "w").write(text.replace("nodePort: 30080", "nodePort: not-a-number"))
PY
expect_failure "invalid Kubernetes manifest" "$WORK_DIR/broken_k8s.log" "" \
    bash -c "'$KUBECTL' kustomize '$CASE/k8s' | '$KUBECONFORM' -strict -summary"

echo
echo "Negative validation summary:"
echo "  detected with expected evidence : $DETECTED"
echo "  detected with other evidence    : $DETECTED_OTHER"
echo "  missed                          : $MISSED"

[[ $MISSED -eq 0 && $DETECTED_OTHER -eq 0 ]]
