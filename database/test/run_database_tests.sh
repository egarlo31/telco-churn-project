#!/usr/bin/env bash
#
# Run the PostgreSQL schema tests against a throwaway cluster.
#
# Requirements: initdb, pg_ctl and psql on PATH (Homebrew PostgreSQL, or the
# official postgres image / CI service).
#
# Modes:
#   - default: a temporary local cluster is created, tested and destroyed;
#   - external: set DATABASE_TEST_URL to an EMPTY database, e.g.
#       DATABASE_TEST_URL=postgresql://postgres:postgres@localhost:5432/churn_test
#
# The script refuses to run against a database that already has tables.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MIGRATIONS_DIR="$ROOT_DIR/database/migrations"
SEED_FILE="$ROOT_DIR/database/seed.sql"
TEST_FILE="$ROOT_DIR/database/test/test_schema_constraints.sql"

TMP_DIR=""
CLUSTER_STARTED=0
PORT="${PGTEST_PORT:-55432}"
DB_NAME="telco_churn_test"

cleanup() {
    if [[ "$CLUSTER_STARTED" -eq 1 ]]; then
        pg_ctl -D "$TMP_DIR/data" -m immediate stop >/dev/null 2>&1 || true
    fi
    if [[ -n "$TMP_DIR" ]]; then
        rm -rf "$TMP_DIR"
    fi
}
trap cleanup EXIT

if [[ -n "${DATABASE_TEST_URL:-}" ]]; then
    PSQL=(psql "$DATABASE_TEST_URL")
    echo "Using external database: ${DATABASE_TEST_URL%%@*}@..."
else
    for binary in initdb pg_ctl psql; do
        if ! command -v "$binary" >/dev/null 2>&1; then
            echo "ERROR: '$binary' not found on PATH." >&2
            exit 1
        fi
    done

    TMP_DIR="$(mktemp -d)"
    initdb -D "$TMP_DIR/data" -U postgres --auth=trust >/dev/null
    pg_ctl -D "$TMP_DIR/data" -o "-p $PORT -k $TMP_DIR" -l "$TMP_DIR/postgres.log" start >/dev/null
    CLUSTER_STARTED=1
    createdb -h "$TMP_DIR" -p "$PORT" -U postgres "$DB_NAME"
    PSQL=(psql -h "$TMP_DIR" -p "$PORT" -U postgres -d "$DB_NAME")
    echo "Started temporary PostgreSQL cluster on port $PORT"
fi

EXISTING_TABLES="$("${PSQL[@]}" -tAc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';")"
if [[ "$EXISTING_TABLES" != "0" ]]; then
    echo "ERROR: target database is not empty ($EXISTING_TABLES tables). Refusing to modify it." >&2
    exit 1
fi

echo "Applying migrations..."
for migration in "$MIGRATIONS_DIR"/V*.sql; do
    echo "  - $(basename "$migration")"
    "${PSQL[@]}" -v ON_ERROR_STOP=1 -q -f "$migration"
done

echo "Loading seed data..."
"${PSQL[@]}" -v ON_ERROR_STOP=1 -q -f "$SEED_FILE"

echo "Running constraint tests..."
"${PSQL[@]}" -v ON_ERROR_STOP=1 -f "$TEST_FILE"

echo "Database tests passed."
