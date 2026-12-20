#!/usr/bin/env bash
# Destroy the AWS stack. Shows the destroy plan and requires confirmation.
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
aws sts get-caller-identity >/dev/null 2>&1 || fail "no valid AWS credentials configured."

if [[ ! -f terraform.tfstate ]]; then
    fail "no terraform.tfstate found: nothing to destroy in this directory."
fi

terraform init -input=false
terraform plan -destroy -input=false -out=destroy.tfplan

echo
echo "============================================================"
terraform show -no-color destroy.tfplan | sed -n '1,80p'
echo "============================================================"
echo "This DELETES the AWS resources above. The RDS instance may take a final snapshot depending on configuration."
read -r -p "Type 'destroy' to continue (anything else aborts): " approval
[[ "$approval" == "destroy" ]] || { echo "Aborted. Nothing was destroyed."; exit 0; }

terraform apply -input=false destroy.tfplan
rm -f destroy.tfplan

echo "AWS stack destroyed."
