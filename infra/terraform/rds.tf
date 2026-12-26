resource "aws_db_subnet_group" "main" {
  name       = "${local.name_prefix}-db-subnets"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "postgres" {
  identifier = "${local.name_prefix}-postgres"

  engine         = "postgres"
  engine_version = "17"
  instance_class = var.db_instance_class

  allocated_storage = var.db_allocated_storage
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = var.db_name
  username = var.db_username

  # RDS generates and rotates the master password and stores it in Secrets
  # Manager. No database password is written to Terraform state.
  manage_master_user_password = true

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  publicly_accessible    = false

  multi_az                = var.db_multi_az
  backup_retention_period = var.db_backup_retention_days
  skip_final_snapshot     = var.db_skip_final_snapshot
  deletion_protection     = var.db_deletion_protection

  auto_minor_version_upgrade   = true
  performance_insights_enabled = false

  apply_immediately = true
}

# RDS rotates the managed master password automatically (every 7 days unless
# changed here). ECS reads the secret only when a container starts, so after
# each rotation new database connections fail until Spring Boot is redeployed.
# A long interval keeps that window rare; redeploy after every rotation with:
#   aws ecs update-service --cluster <cluster> --service <springboot> --force-new-deployment
# Unverified against a live account: if the provider or API rejects a custom
# schedule for an RDS-managed secret, remove this resource and keep the
# manual redeploy step.
resource "aws_secretsmanager_secret_rotation" "db_master" {
  secret_id = aws_db_instance.postgres.master_user_secret[0].secret_arn

  rotation_rules {
    automatically_after_days = var.db_password_rotation_days
  }
}
