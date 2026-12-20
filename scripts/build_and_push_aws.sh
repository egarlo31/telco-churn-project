#!/usr/bin/env bash
# Build and push both images to the ECR repositories created by Terraform.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="$ROOT_DIR/infra/terraform"
cd "$TF_DIR"

REGION="$(terraform output -raw aws_region)"
FASTAPI_REPO="$(terraform output -raw fastapi_ecr_url)"
SPRINGBOOT_REPO="$(terraform output -raw springboot_ecr_url)"
TAG="${IMAGE_TAG:-$(git -C "$ROOT_DIR" rev-parse --short HEAD)}"

REGISTRY="${FASTAPI_REPO%%/*}"

echo "Logging in to $REGISTRY ($REGION)..."
aws ecr get-login-password --region "$REGION" \
    | docker login --username AWS --password-stdin "$REGISTRY"

echo "Building images with tag $TAG..."
cd "$ROOT_DIR"
docker build -t "$FASTAPI_REPO:$TAG" -t "$FASTAPI_REPO:latest" .
docker build -f springboot/Dockerfile -t "$SPRINGBOOT_REPO:$TAG" -t "$SPRINGBOOT_REPO:latest" .

echo "Pushing images..."
docker push "$FASTAPI_REPO:$TAG"
docker push "$FASTAPI_REPO:latest"
docker push "$SPRINGBOOT_REPO:$TAG"
docker push "$SPRINGBOOT_REPO:latest"

echo "Images pushed:"
echo "  $FASTAPI_REPO:$TAG"
echo "  $SPRINGBOOT_REPO:$TAG"
