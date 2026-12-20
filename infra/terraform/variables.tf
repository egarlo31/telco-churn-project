locals {
  name_prefix = "${var.project}-${var.environment}"
  common_tags = {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

variable "aws_region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Project name used to prefix resources."
  type        = string
  default     = "telco-churn"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "Two public subnet CIDRs (ALB and ECS tasks)."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "private_subnet_cidrs" {
  description = "Two private subnet CIDRs (RDS only, no NAT gateway)."
  type        = list(string)
  default     = ["10.20.11.0/24", "10.20.12.0/24"]
}

variable "allowed_ingress_cidr" {
  description = "CIDR allowed to reach the ALB. Restrict this in real deployments."
  type        = string
  default     = "0.0.0.0/0"
}

variable "acm_certificate_arn" {
  description = "ACM certificate ARN. When set, the ALB serves HTTPS and redirects HTTP to HTTPS."
  type        = string
  default     = null
}

variable "app_auth_username" {
  description = "HTTP Basic username for the business API."
  type        = string
  default     = "telco"
}

variable "app_auth_password_secret_arn" {
  description = "ARN of an existing Secrets Manager JSON secret with a 'password' key for the API user. Created outside Terraform so it never enters state."
  type        = string
}

variable "db_instance_class" {
  description = "RDS instance class. db.t4g.micro is the cheapest option."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_name" {
  description = "Initial database name."
  type        = string
  default     = "telco_churn"
}

variable "db_username" {
  description = "Database master username."
  type        = string
  default     = "telco_app"
}

variable "db_allocated_storage" {
  description = "RDS storage in GiB."
  type        = number
  default     = 20
}

variable "db_multi_az" {
  description = "Run RDS in multiple AZs (production; roughly doubles the instance cost)."
  type        = bool
  default     = false
}

variable "db_backup_retention_days" {
  description = "Automated backup retention in days (0 disables backups)."
  type        = number
  default     = 1
}

variable "db_deletion_protection" {
  description = "Protect the RDS instance from deletion."
  type        = bool
  default     = false
}

variable "db_skip_final_snapshot" {
  description = "Skip the final RDS snapshot on destroy (dev only)."
  type        = bool
  default     = true
}

variable "ecr_image_tag_mutability" {
  description = "ECR tag mutability: MUTABLE for dev, IMMUTABLE for production."
  type        = string
  default     = "MUTABLE"
}

variable "enable_container_insights" {
  description = "Enable ECS Container Insights (extra CloudWatch cost)."
  type        = bool
  default     = false
}

variable "fastapi_image_tag" {
  description = "ECR tag for the FastAPI image."
  type        = string
  default     = "latest"
}

variable "springboot_image_tag" {
  description = "ECR tag for the Spring Boot image."
  type        = string
  default     = "latest"
}

variable "fastapi_cpu" {
  description = "Fargate CPU units for FastAPI (256 = 0.25 vCPU)."
  type        = number
  default     = 256
}

variable "fastapi_memory" {
  description = "Fargate memory (MiB) for FastAPI."
  type        = number
  default     = 512
}

variable "springboot_cpu" {
  description = "Fargate CPU units for Spring Boot."
  type        = number
  default     = 256
}

variable "springboot_memory" {
  description = "Fargate memory (MiB) for Spring Boot."
  type        = number
  default     = 512
}

variable "log_retention_days" {
  description = "CloudWatch log retention."
  type        = number
  default     = 7
}
