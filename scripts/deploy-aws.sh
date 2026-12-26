#!/usr/bin/env bash
# Deploy to AWS in two approved steps, so no ECS service starts before its
# image exists:
#   1. create the ECR repositories (free), then build and push the images;
#   2. plan and apply everything else (ALB, ECS, RDS, ... - billable).
# Each step shows the COMPLETE Terraform plan and needs explicit approval.
# All three images share one versioned tag (IMAGE_TAG, or the git version).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="$ROOT_DIR/infra/terraform"
# shellcheck source=scripts/aws-common.sh
source "$ROOT_DIR/scripts/aws-common.sh"
cd "$TF_DIR"

command -v terraform >/dev/null 2>&1 || fail "terraform is not installed."
command -v aws >/dev/null 2>&1 || fail "the AWS CLI is not installed."
command -v docker >/dev/null 2>&1 || fail "docker is not installed."
docker info >/dev/null 2>&1 || fail "the Docker daemon is not running."

aws sts get-caller-identity >/dev/null 2>&1 || fail "no valid AWS credentials configured."
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
echo "AWS account: $ACCOUNT"

if [[ ! -f terraform.tfvars ]]; then
    fail "terraform.tfvars not found. Copy terraform.tfvars.example and review it."
fi

if ! grep -Eq '^[[:space:]]*budget_alert_email[[:space:]]*=[[:space:]]*"' terraform.tfvars; then
    echo "WARNING: budget_alert_email is not set in terraform.tfvars, so no AWS Budgets"
    echo "         alert will be created. The ALB and RDS bill by the hour."
fi

TAG="$(resolve_image_tag "$ROOT_DIR")"
export IMAGE_TAG="$TAG"
TAG_VARS=(
    -var "fastapi_image_tag=$TAG"
    -var "springboot_image_tag=$TAG"
    -var "frontend_image_tag=$TAG"
)
echo "Image tag for this deployment: $TAG"

echo "Initializing Terraform..."
terraform init -input=false

confirm() {
    local word="$1" prompt="$2" answer
    read -r -p "$prompt Type '$word' to continue (anything else aborts): " answer
    [[ "$answer" == "$word" ]] || { echo "Aborted."; exit 0; }
}

# ---- Step 1: image repositories -------------------------------------------
echo
echo "Step 1/2: ECR repositories (no hourly cost)"
terraform plan -input=false "${TAG_VARS[@]}" -out=tfplan-ecr \
    -target=aws_ecr_repository.fastapi \
    -target=aws_ecr_repository.springboot \
    -target=aws_ecr_repository.frontend \
    -target=aws_ecr_lifecycle_policy.keep_last_10
show_plan tfplan-ecr
confirm apply "Create the ECR repositories?"
terraform apply -input=false tfplan-ecr
rm -f tfplan-ecr

echo
echo "Building and pushing the images..."
"$ROOT_DIR/scripts/build_and_push_aws.sh"

# ---- Step 2: everything else ----------------------------------------------
echo
echo "Step 2/2: the rest of the stack (billable resources)"
terraform plan -input=false "${TAG_VARS[@]}" -out=tfplan
show_plan tfplan
confirm apply "Provision these resources?"
terraform apply -input=false tfplan
rm -f tfplan

CLUSTER="$(terraform output -raw ecs_cluster_name)"
SPRINGBOOT_SERVICE="$(terraform output -raw springboot_service_name)"
FRONTEND_SERVICE="$(terraform output -raw frontend_service_name)"

echo
echo "AWS deployment requested:"
echo "  App: $(terraform output -raw app_url)"
echo "  API: $(terraform output -raw app_url)/api/health"
echo "ECS rollouts continue in the background; check with:"
echo "  aws ecs describe-services --cluster $CLUSTER --services $SPRINGBOOT_SERVICE $FRONTEND_SERVICE"
echo
echo "After each automatic RDS password rotation, redeploy Spring Boot (it reads"
echo "the secret only at start):"
echo "  aws ecs update-service --cluster $CLUSTER --service $SPRINGBOOT_SERVICE --force-new-deployment"
