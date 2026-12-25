#!/usr/bin/env bash
# Destroy the AWS stack. Works with local and remote (S3) state: after
# `terraform init` the state itself decides whether anything exists.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TF_DIR="$ROOT_DIR/infra/terraform"
# shellcheck source=scripts/aws-common.sh
source "$ROOT_DIR/scripts/aws-common.sh"
cd "$TF_DIR"

command -v terraform >/dev/null 2>&1 || fail "terraform is not installed."
command -v aws >/dev/null 2>&1 || fail "the AWS CLI is not installed."
aws sts get-caller-identity >/dev/null 2>&1 || fail "no valid AWS credentials configured."

terraform init -input=false

if ! STATE="$(terraform state list 2>&1)"; then
    if grep -q "No state file was found" <<<"$STATE"; then
        STATE=""
    else
        echo "$STATE" >&2
        fail "could not read the Terraform state."
    fi
fi
if [[ -z "$STATE" ]]; then
    echo "The Terraform state contains no resources: nothing to destroy."
    exit 0
fi
echo "Resources tracked in state: $(wc -l <<<"$STATE" | tr -d ' ')"

# The image tags are required inputs but irrelevant when destroying.
terraform plan -destroy -input=false \
    -var "fastapi_image_tag=destroy" \
    -var "springboot_image_tag=destroy" \
    -var "frontend_image_tag=destroy" \
    -out=destroy.tfplan
show_plan destroy.tfplan
echo "This DELETES the AWS resources above. The RDS instance may take a final snapshot depending on configuration."
read -r -p "Type 'destroy' to continue (anything else aborts): " approval
[[ "$approval" == "destroy" ]] || { echo "Aborted. Nothing was destroyed."; exit 0; }

terraform apply -input=false destroy.tfplan
rm -f destroy.tfplan

echo "AWS stack destroyed."
echo "The AWS Budgets alert was part of this stack and is gone too: check the"
echo "Billing console in a day or two to confirm nothing is still being charged."
