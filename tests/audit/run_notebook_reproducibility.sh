#!/usr/bin/env bash
# Re-execute every notebook in a throwaway copy of the repository.
#
# The real notebooks, data splits and artifacts are never touched. After the
# run, compare the sandbox outputs with the committed ones.
#
# Usage: ./tests/audit/run_notebook_reproducibility.sh [sandbox-dir]
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SANDBOX="${1:-/private/var/folders/cq/v1wmqqp55397gcg9cpqp55tw0000gn/T/opencode/repo-sandbox}"
JUPYTER="$ROOT_DIR/.venv/bin/jupyter"

[[ -x "$JUPYTER" ]] || { echo "ERROR: jupyter not found in $ROOT_DIR/.venv" >&2; exit 1; }

if [[ -d "$SANDBOX" ]]; then
    echo "Sandbox already exists, reusing: $SANDBOX"
else
    mkdir -p "$SANDBOX"
    rsync -a \
        --exclude '.git' \
        --exclude '.venv' \
        --exclude '__pycache__' \
        --exclude '.pytest_cache' \
        --exclude '.ruff_cache' \
        --exclude 'springboot/target' \
        --exclude 'infra/terraform/.terraform' \
        "$ROOT_DIR/" "$SANDBOX/"
fi

cd "$SANDBOX/notebooks"

for notebook in $(find . -maxdepth 1 -name '*.ipynb' | sort); do
    echo "=== Executing $notebook ==="
    "$JUPYTER" nbconvert \
        --to notebook \
        --execute \
        --inplace \
        --ExecutePreprocessor.timeout=7200 \
        "$notebook" 2>&1 | grep -v "TCP without encryption" || exit 1
done

echo "All notebooks re-executed in the sandbox: $SANDBOX"
