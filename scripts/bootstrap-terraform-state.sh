#!/usr/bin/env bash
# Bootstrap the encrypted remote Terraform state bucket.
#
# This script CREATES AWS RESOURCES (an S3 bucket). It is intentionally not
# executed by CI or by the remediation. Run it manually with --yes after
# reviewing the commands and after securing AWS credentials.
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"

if [[ "${1:-}" != "--yes" ]]; then
    echo "This will create a versioned, encrypted S3 bucket for Terraform state in $REGION."
    echo "Re-run with --yes to proceed."
    exit 0
fi

command -v aws >/dev/null 2>&1 || { echo "ERROR: AWS CLI not installed." >&2; exit 1; }
aws sts get-caller-identity >/dev/null 2>&1 || { echo "ERROR: no valid AWS credentials." >&2; exit 1; }

ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${TF_STATE_BUCKET:-telco-churn-tfstate-$ACCOUNT_ID}"

echo "Creating state bucket: $BUCKET ($REGION)"
if [[ "$REGION" == "us-east-1" ]]; then
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION"
else
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" \
        --create-bucket-configuration LocationConstraint="$REGION"
fi

aws s3api put-bucket-versioning \
    --bucket "$BUCKET" \
    --versioning-configuration Status=Enabled

aws s3api put-bucket-encryption \
    --bucket "$BUCKET" \
    --server-side-encryption-configuration \
    '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"},"BucketKeyEnabled":true}]}'

aws s3api put-public-access-block \
    --bucket "$BUCKET" \
    --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

cat <<EOF

State bucket ready: $BUCKET

Next steps:
  1. cp infra/terraform/backend.tf.example infra/terraform/backend.tf
  2. set bucket = "$BUCKET" (and the region) in backend.tf
  3. cd infra/terraform && terraform init -migrate-state

Restrict access to this bucket with IAM. Do not add it to a public policy.
EOF
