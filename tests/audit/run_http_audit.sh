#!/usr/bin/env bash
# HTTP-level audit of the Spring Boot + FastAPI + PostgreSQL stack running
# under the isolated compose project "telco-audit" (ports 18080/18000/15433).
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

API=http://localhost:18080
PROJECT=telco-audit
DB_CONTAINER=telco-audit-db-1
PASS=0
FAIL=0

check() { # check <name> <expected> <actual>
    if [[ "$2" == "$3" ]]; then
        echo "PASS  $1 (expected $2)"
        PASS=$((PASS + 1))
    else
        echo "FAIL  $1 (expected $2, got $3)"
        FAIL=$((FAIL + 1))
    fi
}

status() { curl -s -o /tmp/audit_body.json -w '%{http_code}' "$@"; }

psql_audit() {
    docker exec "$DB_CONTAINER" psql -U telco_app -d telco_churn -tAc "$1" | tr -d '[:space:]'
}

CUSTOMER='{"customerId":"AUDIT-001","gender":"Female","seniorCitizen":0,"partner":"No","dependents":"No","phoneService":"Yes","multipleLines":"No","internetService":"Fiber optic","onlineSecurity":"No","onlineBackup":"No","deviceProtection":"No","techSupport":"No","streamingTv":"No","streamingMovies":"No","contract":"Month-to-month","paperlessBilling":"Yes","paymentMethod":"Electronic check","tenure":2,"monthlyCharges":70.70,"totalCharges":151.65,"churn":null}'

echo "=== Customer CRUD ==="
check "create customer" 201 "$(status -X POST "$API/api/customers" -H 'Content-Type: application/json' -d "$CUSTOMER")"
check "duplicate customer" 409 "$(status -X POST "$API/api/customers" -H 'Content-Type: application/json' -d "$CUSTOMER")"
check "get customer" 200 "$(status "$API/api/customers/AUDIT-001")"
check "list customers" 200 "$(status "$API/api/customers?page=0&size=5")"
check "unknown customer" 404 "$(status "$API/api/customers/NOPE")"

UPDATED="${CUSTOMER/\"tenure\":2/\"tenure\":24}"
UPDATED="${UPDATED/\"contract\":\"Month-to-month\"/\"contract\":\"One year\"}"
check "update customer" 200 "$(status -X PUT "$API/api/customers/AUDIT-001" -H 'Content-Type: application/json' -d "$UPDATED")"
check "update persisted" 24 "$(psql_audit "SELECT tenure FROM customers WHERE customer_id='AUDIT-001';")"

INVALID="${CUSTOMER/AUDIT-001/AUDIT-BAD}"
INVALID="${INVALID/\"gender\":\"Female\"/\"gender\":\"Robot\"}"
check "invalid payload" 400 "$(status -X POST "$API/api/customers" -H 'Content-Type: application/json' -d "$INVALID")"
grep -q 'fieldErrors' /tmp/audit_body.json && echo "PASS  validation fieldErrors present" && PASS=$((PASS+1)) || { echo "FAIL  validation fieldErrors missing"; FAIL=$((FAIL+1)); }

echo "=== Prediction through FastAPI ==="
check "predict unknown customer" 404 "$(status -X POST "$API/api/predictions" -H 'Content-Type: application/json' -d '{"customerId":"NOPE"}')"
check "invalid threshold" 400 "$(status -X POST "$API/api/predictions" -H 'Content-Type: application/json' -d '{"customerId":"AUDIT-001","decisionThreshold":1.5}')"
check "create prediction" 201 "$(status -X POST "$API/api/predictions" -H 'Content-Type: application/json' -d '{"customerId":"AUDIT-001"}')"
REQUEST_ID=$(.venv/bin/python -c 'import json; print(json.load(open("/tmp/audit_body.json"))["requestId"])')
echo "      requestId=$REQUEST_ID $(cat /tmp/audit_body.json)"
check "get prediction" 200 "$(status "$API/api/predictions/$REQUEST_ID")"
check "request persisted" 1 "$(psql_audit "SELECT COUNT(*) FROM prediction_requests WHERE customer_id='AUDIT-001';")"
check "result persisted" 1 "$(psql_audit "SELECT COUNT(*) FROM predictions WHERE request_id=$REQUEST_ID;")"
check "threshold stored" "0.3900" "$(psql_audit "SELECT decision_threshold FROM predictions WHERE request_id=$REQUEST_ID;")"
check "customer FK valid" 1 "$(psql_audit "SELECT COUNT(*) FROM prediction_requests pr JOIN customers c ON c.customer_id=pr.customer_id WHERE pr.request_id=$REQUEST_ID;")"

echo "=== FastAPI outage: 502 and no partial writes ==="
docker compose -p "$PROJECT" stop fastapi >/dev/null
BEFORE=$(psql_audit "SELECT COUNT(*) FROM prediction_requests;")
check "predict with ML down" 502 "$(status -m 20 -X POST "$API/api/predictions" -H 'Content-Type: application/json' -d '{"customerId":"AUDIT-001"}')"
AFTER=$(psql_audit "SELECT COUNT(*) FROM prediction_requests;")
check "no orphan request written" "$BEFORE" "$AFTER"
docker compose -p "$PROJECT" start fastapi >/dev/null
for _ in $(seq 1 30); do curl -fsS http://localhost:18000/ready >/dev/null 2>&1 && break; sleep 2; done
check "predict after ML recovery" 201 "$(status -X POST "$API/api/predictions" -H 'Content-Type: application/json' -d '{"customerId":"AUDIT-001"}')"

echo "=== Database restart: persistence ==="
ROWS_BEFORE=$(psql_audit "SELECT COUNT(*) FROM predictions;")
docker compose -p "$PROJECT" restart db >/dev/null
for _ in $(seq 1 30); do docker exec "$DB_CONTAINER" pg_isready -U telco_app -d telco_churn >/dev/null 2>&1 && break; sleep 2; done
sleep 5
ROWS_AFTER=$(psql_audit "SELECT COUNT(*) FROM predictions;")
check "rows survive db restart" "$ROWS_BEFORE" "$ROWS_AFTER"
check "api works after db restart" 200 "$(status -m 40 "$API/api/customers/AUDIT-001")"

echo "=== Database outage: 500 without leaking internals ==="
docker compose -p "$PROJECT" stop db >/dev/null
CODE=$(status -m 45 "$API/api/customers/AUDIT-001")
check "db down returns 5xx" "500" "$CODE"
grep -qi 'jdbc\|hibernate\|exception' /tmp/audit_body.json && { echo "FAIL  internal details leaked: $(cat /tmp/audit_body.json)"; FAIL=$((FAIL+1)); } || { echo "PASS  no internal details leaked"; PASS=$((PASS+1)); }
docker compose -p "$PROJECT" start db >/dev/null
for _ in $(seq 1 30); do docker exec "$DB_CONTAINER" pg_isready -U telco_app -d telco_churn >/dev/null 2>&1 && break; sleep 2; done
sleep 8
check "api recovers after db restart" 200 "$(status -m 45 "$API/api/customers/AUDIT-001")"

echo
echo "HTTP audit summary: PASS=$PASS FAIL=$FAIL"
[[ "$FAIL" -eq 0 ]]
