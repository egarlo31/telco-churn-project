# AWS deployment (Terraform)

Cost-conscious architecture for the Telco Churn platform:

```
Internet
   |
   v
ALB (public subnets, HTTP or HTTPS)
   |-- /api/*  -->  ECS Fargate: Spring Boot --(Cloud Map: fastapi.telco.local)--> ECS Fargate: FastAPI
   |                     |
   |                     v
   |               RDS PostgreSQL (private subnets)
   |
   `-- /*      -->  ECS Fargate: frontend (React SPA on Nginx, incl. /model-info/)
```

The ALB sends `/api/*` straight to Spring Boot and everything else to the
frontend. Nginx still has an `/api/` proxy as a fallback; its upstream is the
`API_UPSTREAM` environment variable (`http://springboot:8080` in Compose and
Kubernetes, `http://springboot.telco.local:8080` on ECS through Cloud Map) and
is resolved per request, so the container starts even if the API is not up yet.

- **No NAT gateway**: Fargate tasks run in public subnets with public IPs and
  restricted security groups; RDS stays private. This saves roughly
  $32/month.
- **No EKS**: Kubernetes remains the alternative path documented in `k8s/`.
- Single-AZ RDS `db.t4g.micro` with 20 GiB gp3 by default (production profile
  enables multi-AZ).
- CloudWatch logs retained for 7 days by default.
- **RDS manages the master password** in Secrets Manager
  (`manage_master_user_password = true`), so no database password is written
  to Terraform state.

## Estimated cost (us-east-1, estimates only)

These are estimates, not billing data. Check the AWS pricing pages for
current numbers.

| Resource | Development estimate |
|---|---|
| ALB | ~$16 / month + LCU usage |
| 3 Fargate tasks (0.25 vCPU, 0.5 GiB) | ~$13 / month |
| RDS db.t4g.micro (single-AZ) | ~$12-15 / month |
| RDS 20 GiB gp3 | ~$2-3 / month |
| ECR, CloudWatch, Secrets Manager, Cloud Map | ~$3-5 / month |
| **Total (dev)** | **~$50-55 / month** |

The production profile (multi-AZ `db.t4g.small`, longer log/backup retention,
Container Insights) is substantially more expensive. There is no AWS cost
verification in this project - see the deferred items.

## State bootstrap (required before real use)

Terraform state can contain sensitive values. Marking a variable `sensitive`
only hides it from CLI output; **it does not encrypt or remove it from state**.
Never commit state or `terraform.tfvars`.

1. Create an S3 bucket for state, with versioning, default SSE encryption and
   public access blocked:

   ```bash
   ./scripts/bootstrap-terraform-state.sh        # prints what it would do
   ./scripts/bootstrap-terraform-state.sh --yes  # creates the bucket
   ```

2. Configure the backend:

   ```bash
   cp backend.tf.example backend.tf
   # set bucket / region
   terraform init -migrate-state
   ```

3. Restrict bucket access with IAM to the deployment role only. Terraform
   >= 1.10 locks state through S3 itself (`use_lockfile = true`), so no
   DynamoDB table is required.

`backend.tf` is local configuration and should not be committed with a real
bucket name if your organization treats account identifiers as sensitive.

## Credentials

- Database master password: generated and rotated by RDS into an
  AWS-managed Secrets Manager secret. ECS injects it with the `:password::`
  JSON key syntax.
- API authentication password: create a JSON secret **outside Terraform**
  (so it never enters state) and pass its ARN:

  ```bash
  aws secretsmanager create-secret \
      --name telco-churn/app-auth \
      --secret-string '{"password":"'"$(openssl rand -base64 24)"'"}'
  ```

  Then set `app_auth_password_secret_arn` in `terraform.tfvars`.
  The API username is `app_auth_username` (default `telco`).

## Budget alert

Set `budget_alert_email` (and optionally `monthly_budget_usd`, default 60) to
create an AWS Budgets alert: an email at 80 % of the budget (actual) and at
100 % (forecast). The deploying identity needs `budgets:*`. The budget belongs
to the stack, so `make destroy-aws` removes it as well: check the Billing
console after destroying.

## Database password rotation

RDS rotates the managed master password automatically (every 7 days by
default). ECS injects the secret only when a container starts, so after a
rotation new database connections fail until Spring Boot is redeployed.
`db_password_rotation_days` (default 90) stretches the interval; redeploy
after every rotation:

```bash
aws ecs update-service --cluster <cluster> --service <springboot-service> --force-new-deployment
```

(`make deploy-aws` prints the exact command with your names.) A way to learn
more is an EventBridge rule on the rotation event that triggers that
redeployment automatically. The custom schedule on an RDS-managed secret has
not been applied to a real account; if AWS rejects it, delete
`aws_secretsmanager_secret_rotation.db_master` and keep the manual redeploy.

## Image tags

Only one versioned tag is published, and the same value is passed to
Terraform as `fastapi_image_tag`, `springboot_image_tag` and
`frontend_image_tag` (they have no defaults and are not set in tfvars):

```bash
IMAGE_TAG=v1.0.0 make deploy-aws   # explicit release tag
make deploy-aws                    # git describe; the working tree must be clean
```

`latest` is never pushed or accepted, so immutable ECR repositories
(production profile) work and re-running the deployment skips images that
already exist.

## HTTPS

The ALB serves HTTP unless an ACM certificate ARN is supplied. Over plain HTTP
HTTP Basic sends the username and password in clear text, so Terraform
**refuses** `allowed_ingress_cidr = "0.0.0.0/0"` without a certificate (set
your own `x.x.x.x/32`, or `allow_insecure_open_http = true` knowing only
throwaway credentials are used). A free ACM certificate needs your own domain.
Without a domain, putting CloudFront in front would give the browser HTTPS on
its own address, but the CloudFront-to-ALB hop would still be HTTP; that is not
implemented here.

```hcl
acm_certificate_arn = "arn:aws:acm:us-east-1:123456789012:certificate/..."
```

With a certificate, Terraform creates an HTTPS listener (TLS 1.2/1.3 policy)
and redirects HTTP to HTTPS. The certificate must already exist in ACM and
match the domain used to reach the ALB. **HTTPS has not been verified in a
live environment** - this is a deferred ticket.

## Configuration profiles

| Setting | Development (`terraform.tfvars.example`) | Production (`terraform.tfvars.production.example`) |
|---|---|---|
| `db_instance_class` | db.t4g.micro | db.t4g.small |
| `db_multi_az` | false | true |
| `db_backup_retention_days` | 1 | 14 |
| `db_deletion_protection` | false | true |
| `db_skip_final_snapshot` | true | false |
| `ecr_image_tag_mutability` | MUTABLE | IMMUTABLE |
| `enable_container_insights` | false | true |
| `acm_certificate_arn` | null | certificate ARN |
| `allowed_ingress_cidr` | 0.0.0.0/0 | corporate CIDR |

## Usage

Prerequisites: Terraform >= 1.7, AWS CLI v2 with credentials, Docker.

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform validate
```

The repository Makefile wraps the workflow. Every plan is shown in full and
needs an explicit `apply` / `destroy`:

```bash
make deploy-aws   # step 1: ECR repositories -> push images; step 2: everything else
make destroy-aws  # works with local and S3 state (reads `terraform state list`)
```

The two-step deployment guarantees the images exist before ECS starts any
service. `destroy-aws` no longer needs a local `terraform.tfstate`: after
`terraform init` it asks the (remote) state whether anything exists.

## Security groups

- ALB: 80/443 from `allowed_ingress_cidr`; egress to ECS on 8080 only.
- ECS tasks: 8080 from the ALB and from other tasks (frontend to Spring Boot),
  8000 from other tasks; egress for image pulls, logs, Secrets Manager and RDS.
- RDS: 5432 from ECS tasks only; no egress.

## Notes and limitations

- ECS tasks have public IPs (no NAT gateway). Inbound access is limited by
  security groups, but this is a cost/security trade-off to review.
- No WAF, no VPC flow logs, no ALB access logs.
- The ALB listener is HTTP-only unless a certificate is provided; see HTTPS.
- `/actuator/*` is not routed through the ALB (only `/api/*` and the SPA).
- No AWS resources are created by CI. The GitHub Actions workflow only runs
  `terraform fmt -check` and `terraform validate`.
- Nothing in this directory has been applied to a real AWS account in this
  project; provider-specific behavior is unverified.
