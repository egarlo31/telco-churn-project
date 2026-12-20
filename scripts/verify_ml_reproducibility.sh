#!/usr/bin/env bash
# Full ML reproducibility check.
#
# Copies the repository to a sandbox, re-executes every notebook there and
# compares the regenerated artifacts with the released ones using documented
# tolerances (never exact floating-point equality across hardware).
#
# The real notebooks and artifacts are never modified.
#
# Usage:
#   ./scripts/verify_ml_reproducibility.sh
#   NOTEBOOK_PREFIXES="07 08 09" ./scripts/verify_ml_reproducibility.sh   # quick local check
#   KEEP_SANDBOX=1 ./scripts/verify_ml_reproducibility.sh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SANDBOX="${SANDBOX_DIR:-$(mktemp -d "${TMPDIR:-/tmp}/telco-repro.XXXXXX")}"

if [[ -x "$ROOT_DIR/.venv/bin/jupyter" ]]; then
    JUPYTER="$ROOT_DIR/.venv/bin/jupyter"
    PYTHON="$ROOT_DIR/.venv/bin/python"
else
    JUPYTER="$(command -v jupyter)" || { echo "ERROR: jupyter not found." >&2; exit 1; }
    PYTHON="$(command -v python)" || { echo "ERROR: python not found." >&2; exit 1; }
fi

cleanup() {
    if [[ "${KEEP_SANDBOX:-0}" != "1" ]]; then
        rm -rf "$SANDBOX"
    else
        echo "Sandbox kept at: $SANDBOX"
    fi
}
trap cleanup EXIT

echo "Sandbox: $SANDBOX"

rsync -a \
    --exclude '.git' \
    --exclude '.venv' \
    --exclude '.tools' \
    --exclude '__pycache__' \
    --exclude '.pytest_cache' \
    --exclude '.ruff_cache' \
    --exclude 'springboot/target' \
    --exclude 'infra/terraform/.terraform' \
    "$ROOT_DIR/" "$SANDBOX/"

cd "$SANDBOX/notebooks"

if [[ -n "${NOTEBOOK_PREFIXES:-}" ]]; then
    NOTEBOOKS=()
    for prefix in $NOTEBOOK_PREFIXES; do
        match="$(find . -maxdepth 1 -name "${prefix}*.ipynb" | sort | head -1)"
        [[ -n "$match" ]] || { echo "ERROR: no notebook matches '$prefix'." >&2; exit 1; }
        NOTEBOOKS+=("$match")
    done
else
    NOTEBOOKS=($(find . -maxdepth 1 -name '*.ipynb' | sort))
fi

for notebook in "${NOTEBOOKS[@]}"; do
    echo "=== Executing $notebook ==="
    "$JUPYTER" nbconvert \
        --to notebook \
        --execute \
        --inplace \
        --ExecutePreprocessor.timeout=7200 \
        "$notebook" 2>&1 | grep -vE "TCP without encryption|LightGBM.*Warning|warnings.warn" || exit 1
done

echo
echo "=== Comparing regenerated artifacts with the released ones ==="
"$PYTHON" "$ROOT_DIR/scripts/compare_ml_artifacts.py" "$ROOT_DIR" "$SANDBOX"
