#!/usr/bin/env bash
# Deploy to the current Kubernetes context.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

command -v kubectl >/dev/null 2>&1 || fail "kubectl is not installed."
command -v docker >/dev/null 2>&1 || fail "docker is not installed."
docker info >/dev/null 2>&1 || fail "the Docker daemon is not running."
kubectl cluster-info >/dev/null 2>&1 || fail "no reachable Kubernetes cluster in the current context."

if [[ ! -f k8s/secret.yaml ]]; then
    fail "k8s/secret.yaml not found. Copy k8s/secret.example.yaml, set a real password and apply it first."
fi

CONTEXT="$(kubectl config current-context)"
echo "Using Kubernetes context: $CONTEXT"

# Single source of truth for image tags: k8s/kustomization.yaml (images:).
image_tag() {
    awk -v name="telco-churn/$1" '
        $1 == "-" && $2 == "name:" { current = $3 }
        $1 == "newTag:" && current == name { gsub(/"/, "", $2); print $2; exit }
    ' k8s/kustomization.yaml
}

FASTAPI_TAG="$(image_tag fastapi)"
SPRINGBOOT_TAG="$(image_tag springboot)"
FRONTEND_TAG="$(image_tag frontend)"
[[ -n "$FASTAPI_TAG" && -n "$SPRINGBOOT_TAG" && -n "$FRONTEND_TAG" ]] \
    || fail "could not read image tags from k8s/kustomization.yaml."

echo "Building images (fastapi:$FASTAPI_TAG, springboot:$SPRINGBOOT_TAG, frontend:$FRONTEND_TAG)..."
docker build -t "telco-churn/fastapi:$FASTAPI_TAG" .
docker build -f springboot/Dockerfile -t "telco-churn/springboot:$SPRINGBOOT_TAG" .
docker build -f frontend/Dockerfile -t "telco-churn/frontend:$FRONTEND_TAG" .

if [[ "$CONTEXT" == kind-* ]]; then
    echo "Loading images into kind cluster..."
    kind load docker-image "telco-churn/fastapi:$FASTAPI_TAG" --name "${CONTEXT#kind-}"
    kind load docker-image "telco-churn/springboot:$SPRINGBOOT_TAG" --name "${CONTEXT#kind-}"
    kind load docker-image "telco-churn/frontend:$FRONTEND_TAG" --name "${CONTEXT#kind-}"
elif [[ "$CONTEXT" == minikube ]]; then
    echo "NOTE: for minikube, build images inside its daemon or run 'minikube image load'."
fi

kubectl apply -f k8s/secret.yaml
kubectl apply -k k8s/

echo "Waiting for the Spring Boot rollout..."
kubectl -n telco-churn rollout status deployment/springboot --timeout=300s
kubectl -n telco-churn rollout status deployment/fastapi --timeout=180s
kubectl -n telco-churn rollout status deployment/frontend --timeout=120s

echo
kubectl -n telco-churn get pods,svc
echo
echo "Open the dashboard with:"
echo "  kubectl -n telco-churn port-forward svc/frontend 3000:8080   # http://localhost:3000"
echo
echo "Access the API directly with:"
echo "  kubectl -n telco-churn port-forward svc/springboot 8080:8080"
echo "  curl http://localhost:8080/api/health"
echo "(The Service is a NodePort on 30080; kind needs port mappings or port-forward.)"
