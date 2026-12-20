#!/usr/bin/env bash
# Execute notebooks in place to verify they run from a clean kernel.
#
# Usage:
#   ./scripts/execute_notebooks.sh            # all notebooks (long)
#   ./scripts/execute_notebooks.sh 07 08 09   # selected notebooks
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON="${PYTHON:-$ROOT_DIR/.venv/bin/python}"
JUPYTER="${JUPYTER:-$ROOT_DIR/.venv/bin/jupyter}"

[[ -x "$PYTHON" ]] || { echo "ERROR: $PYTHON not found. Create the venv first." >&2; exit 1; }
[[ -x "$JUPYTER" ]] || { echo "ERROR: $JUPYTER not found. Install requirements-dev.txt." >&2; exit 1; }

if [[ "$#" -gt 0 ]]; then
    SELECTED=()
    for prefix in "$@"; do
        match="$(find notebooks -maxdepth 1 -name "${prefix}*.ipynb" | sort | head -1)"
        [[ -n "$match" ]] || { echo "ERROR: no notebook matches '$prefix'." >&2; exit 1; }
        SELECTED+=("$(basename "$match")")
    done
else
    SELECTED=()
    while IFS= read -r notebook; do
        SELECTED+=("$(basename "$notebook")")
    done < <(find notebooks -maxdepth 1 -name '*.ipynb' | sort)
fi

cd notebooks
for notebook in "${SELECTED[@]}"; do
    echo "=== Executing $notebook ==="
    "$JUPYTER" nbconvert \
        --to notebook \
        --execute \
        --inplace \
        --ExecutePreprocessor.timeout=7200 \
        "$notebook" 2>&1 | grep -v "TCP without encryption" || exit 1
done

echo "All selected notebooks executed successfully."
