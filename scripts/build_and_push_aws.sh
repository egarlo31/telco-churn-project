#!/usr/bin/env bash
# Build and push the three images to the ECR repositories created by
# Terraform. Only the versioned tag is published (never "latest"); an image
# whose tag already exists is skipped, so the script can be re-run safely
# against immutable repositories.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="$ROOT_DIR/infra/terraform"
# shellcheck source=scripts/aws-common.sh
source "$ROOT_DIR/scripts/aws-common.sh"

TAG="$(resolve_image_tag "$ROOT_DIR")"

cd "$TF_DIR"
REGION="$(terraform output -raw aws_region)"
FASTAPI_REPO="$(terraform output -raw fastapi_ecr_url)"
SPRINGBOOT_REPO="$(terraform output -raw springboot_ecr_url)"
FRONTEND_REPO="$(terraform output -raw frontend_ecr_url)"
REGISTRY="${FASTAPI_REPO%%/*}"

echo "Logging in to $REGISTRY ($REGION)..."
aws ecr get-login-password --region "$REGION" \
    | docker login --username AWS --password-stdin "$REGISTRY"

cd "$ROOT_DIR"

# Fargate tasks run on linux/amd64 by default; force it so images built on
# Apple Silicon do not fail with "exec format error".
build_and_push() {
    local repo="$1" dockerfile="$2"
    local name="${repo#*/}"
    if aws ecr describe-images --region "$REGION" --repository-name "$name" \
        --image-ids "imageTag=$TAG" >/dev/null 2>&1; then
        echo "Skipping $repo:$TAG (already in ECR)."
        return
    fi
    echo "Building $repo:$TAG..."
    docker build --platform linux/amd64 -f "$dockerfile" -t "$repo:$TAG" .
    docker push "$repo:$TAG"
}

build_and_push "$FASTAPI_REPO" Dockerfile
build_and_push "$SPRINGBOOT_REPO" springboot/Dockerfile
build_and_push "$FRONTEND_REPO" frontend/Dockerfile

echo "Images available with tag $TAG:"
echo "  $FASTAPI_REPO:$TAG"
echo "  $SPRINGBOOT_REPO:$TAG"
echo "  $FRONTEND_REPO:$TAG"
