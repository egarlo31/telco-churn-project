resource "aws_cloudwatch_log_group" "fastapi" {
  name              = "/ecs/${local.name_prefix}/fastapi"
  retention_in_days = var.log_retention_days
}

resource "aws_cloudwatch_log_group" "springboot" {
  name              = "/ecs/${local.name_prefix}/springboot"
  retention_in_days = var.log_retention_days
}

resource "aws_cloudwatch_log_group" "frontend" {
  name              = "/ecs/${local.name_prefix}/frontend"
  retention_in_days = var.log_retention_days
}
