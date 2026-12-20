#!/usr/bin/env bash
# Start the full local stack (PostgreSQL + FastAPI + Spring Boot).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

command -v docker >/dev/null 2>&1 || fail "docker is not installed."
docker info >/dev/null 2>&1 || fail "the Docker daemon is not running."
docker compose version >/dev/null 2>&1 || fail "docker compose is not available."

if [[ ! -f .env ]]; then
    fail ".env not found. Copy .env.example to .env and set POSTGRES_PASSWORD."
fi

# shellcheck disable=SC1091
set -a; source .env; set +a
[[ -n "${POSTGRES_PASSWORD:-}" ]] || fail "POSTGRES_PASSWORD is not set in .env."

echo "Building and starting the stack..."
docker compose up -d --build

echo "Waiting for services to become healthy (max 5 minutes)..."
for _ in $(seq 1 60); do
    if docker compose ps --format json \
        | grep -q '"Health":"unhealthy"'; then
        docker compose ps
        docker compose logs --tail=50
        fail "a container reported unhealthy."
    fi

    running="$(docker compose ps --status running --format '{{.Service}}' | sort | tr '\n' ' ')"
    healthy="$(docker compose ps --status running --format '{{.Service}} {{.Health}}' | grep -c ' healthy' || true)"

    if [[ "$healthy" -ge 3 ]]; then
        echo "All services are healthy: $running"
        break
    fi
    sleep 5
done

if [[ "${healthy:-0}" -lt 3 ]]; then
    docker compose ps
    docker compose logs --tail=100
    fail "services did not become healthy in time."
fi

echo
SPRING_PORT="$(docker compose port springboot 8080 | cut -d: -f2)"
echo "Local deployment ready:"
echo "  Spring API: http://localhost:${SPRING_PORT}/api/health (HTTP Basic required for /api/**)"
echo "  FastAPI and PostgreSQL are internal to the Compose network."
echo "  For direct access run: docker compose -f compose.yaml -f compose.dev.yaml up -d"
