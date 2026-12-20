#!/usr/bin/env bash
# Run the Playwright end-to-end suite against an isolated Compose stack.
#
# Ports 13000 (frontend) and 18080 (Spring) are used, with project name
# telco-e2e, so the running development stack is never touched.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PROJECT=telco-e2e
COMPOSE=(docker compose -p "$PROJECT" -f compose.yaml -f tests/audit/compose.frontend.yaml)
FRONTEND_URL=http://localhost:13000
SPRING_URL=http://localhost:18080

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

command -v docker >/dev/null 2>&1 || fail "docker is not installed."
docker info >/dev/null 2>&1 || fail "the Docker daemon is not running."
command -v node >/dev/null 2>&1 || fail "node is not installed."
command -v npm >/dev/null 2>&1 || fail "npm is not installed."
[[ -f .env ]] || fail ".env not found. Copy .env.example and set the values."

# shellcheck disable=SC1091
set -a; source .env; set +a
[[ -n "${POSTGRES_PASSWORD:-}" ]] || fail "POSTGRES_PASSWORD is missing from .env."
[[ -n "${APP_AUTH_USERNAME:-}" ]] || fail "APP_AUTH_USERNAME is missing from .env."
[[ -n "${APP_AUTH_PASSWORD:-}" ]] || fail "APP_AUTH_PASSWORD is missing from .env."

cleanup() {
    # The script changes into frontend/ before running Playwright, so resolve
    # the compose files from the repository root.
    (cd "$ROOT_DIR" && "${COMPOSE[@]}" down -v --remove-orphans) >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Starting isolated E2E stack ($PROJECT)..."
"${COMPOSE[@]}" up -d --build

echo "Waiting for the frontend and Spring Boot..."
for _ in $(seq 1 90); do
    if curl -fsS "$FRONTEND_URL/healthz" >/dev/null 2>&1 \
        && curl -fsS "$SPRING_URL/actuator/health" >/dev/null 2>&1; then
        break
    fi
    sleep 2
done
curl -fsS "$FRONTEND_URL/healthz" >/dev/null || fail "frontend is not healthy."
curl -fsS "$SPRING_URL/actuator/health" >/dev/null || fail "Spring Boot is not healthy."

cd frontend
if [[ ! -d node_modules ]]; then
    npm ci
fi
if [[ "$(uname -s)" == "Linux" ]]; then
    npx playwright install --with-deps chromium
else
    npx playwright install chromium
fi

E2E_BASE_URL="$FRONTEND_URL" \
E2E_USER="$APP_AUTH_USERNAME" \
E2E_PASSWORD="$APP_AUTH_PASSWORD" \
    npx playwright test

# Explicit teardown on success (the EXIT trap covers failures).
cleanup
trap - EXIT
echo "Isolated E2E stack removed."
