terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # State must live in an encrypted remote backend for any real deployment.
  # See backend.tf.example and the "State bootstrap" section of README.md.
  # Never commit .tfstate files.
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}
