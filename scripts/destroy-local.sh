#!/usr/bin/env bash
# Stop the local stack. Data volumes are deleted only after confirmation.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

command -v docker >/dev/null 2>&1 || { echo "ERROR: docker is not installed." >&2; exit 1; }

if [[ "${FORCE:-0}" != "1" ]]; then
    read -r -p "This deletes the PostgreSQL volume and all local data. Type 'yes' to continue: " answer
    [[ "$answer" == "yes" ]] || { echo "Aborted."; exit 0; }
fi

docker compose down --remove-orphans --volumes
echo "Local stack stopped and volumes removed."
