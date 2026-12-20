#!/usr/bin/env bash
# Deploy to AWS. Always shows the Terraform plan and requires explicit
# approval before creating any billable resource.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="$ROOT_DIR/infra/terraform"
cd "$TF_DIR"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

command -v terraform >/dev/null 2>&1 || fail "terraform is not installed."
command -v aws >/dev/null 2>&1 || fail "the AWS CLI is not installed."
command -v docker >/dev/null 2>&1 || fail "docker is not installed."

aws sts get-caller-identity >/dev/null 2>&1 || fail "no valid AWS credentials configured."
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
echo "AWS account: $ACCOUNT"

if [[ ! -f terraform.tfvars ]]; then
    fail "terraform.tfvars not found. Copy terraform.tfvars.example and review it."
fi

echo "Initializing Terraform..."
terraform init -input=false

echo "Generating the plan..."
terraform plan -input=false -out=tfplan

echo
echo "============================================================"
terraform show -no-color tfplan | sed -n '1,80p'
echo "============================================================"
echo "The full plan is above. Review it before continuing."
read -r -p "Type 'apply' to provision these resources (anything else aborts): " approval
[[ "$approval" == "apply" ]] || { echo "Aborted. No resources were created."; exit 0; }

terraform apply -input=false tfplan
rm -f tfplan

echo "Infrastructure created. Building and pushing application images..."
"$ROOT_DIR/scripts/build_and_push_aws.sh"

echo "Forcing new ECS deployments..."
CLUSTER="$(terraform output -raw ecs_cluster_name)"
FASTAPI_SERVICE="$(terraform output -raw fastapi_service_name)"
SPRINGBOOT_SERVICE="$(terraform output -raw springboot_service_name)"
aws ecs update-service --cluster "$CLUSTER" --service "$FASTAPI_SERVICE" --force-new-deployment >/dev/null
aws ecs update-service --cluster "$CLUSTER" --service "$SPRINGBOOT_SERVICE" --force-new-deployment >/dev/null

echo
echo "AWS deployment requested:"
echo "  API: http://$(terraform output -raw alb_dns_name)"
echo "ECS rollouts continue in the background; check with:"
echo "  aws ecs describe-services --cluster $CLUSTER --services $SPRINGBOOT_SERVICE"
