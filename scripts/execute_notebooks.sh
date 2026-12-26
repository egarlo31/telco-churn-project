#!/usr/bin/env bash
# Execute notebooks in place to verify they run from a clean kernel.
#
# Usage:
#   ./scripts/execute_notebooks.sh            # all, in dependency order
#   ./scripts/execute_notebooks.sh 07 08 09   # selected notebooks
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON="${PYTHON:-$ROOT_DIR/.venv/bin/python}"
JUPYTER="${JUPYTER:-$ROOT_DIR/.venv/bin/jupyter}"

[[ -x "$PYTHON" ]] || { echo "ERROR: $PYTHON not found. Create the venv first." >&2; exit 1; }
[[ -x "$JUPYTER" ]] || { echo "ERROR: $JUPYTER not found. Install requirements-dev.txt." >&2; exit 1; }

# shellcheck source=scripts/notebooks-common.sh
source "$ROOT_DIR/scripts/notebooks-common.sh"
NOTEBOOKS="$(select_notebooks notebooks "$@")"

cd notebooks
for notebook in $NOTEBOOKS; do
    echo "=== Executing $notebook ==="
    "$JUPYTER" nbconvert \
        --to notebook \
        --execute \
        --inplace \
        --ExecutePreprocessor.timeout=7200 \
        "$notebook" 2>&1 | grep -v "TCP without encryption" || exit 1
done

echo "All selected notebooks executed successfully."
