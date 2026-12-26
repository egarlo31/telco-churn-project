#!/usr/bin/env bash
# Shared by execute_notebooks.sh and verify_ml_reproducibility.sh. Source it;
# do not execute it.

# Dependency order, not numeric order: 10 (calibration) writes the served model
# and calibration_selection.json, which 07 (threshold), 08 (evaluation and
# metadata hashes) and 09 (SHAP) read. Running 10 last leaves
# model_metadata.json with hashes of files that no longer exist.
NOTEBOOK_ORDER=(01 02 03 04 05 06 10 07 08 09)

# select_notebooks DIR [PREFIX...]: print the notebook file names (all by
# default, or only those prefixes) in dependency order.
select_notebooks() {
    local dir="$1" prefix wanted match
    shift
    for wanted in "$@"; do
        [[ " ${NOTEBOOK_ORDER[*]} " == *" $wanted "* ]] \
            || { echo "ERROR: no notebook matches '$wanted'." >&2; return 1; }
    done
    for prefix in "${NOTEBOOK_ORDER[@]}"; do
        [[ "$#" -eq 0 || " $* " == *" $prefix "* ]] || continue
        match="$(find "$dir" -maxdepth 1 -name "${prefix}_*.ipynb" | sort | head -1)"
        [[ -n "$match" ]] || { echo "ERROR: notebook '$prefix' not found." >&2; return 1; }
        basename "$match"
    done
}
