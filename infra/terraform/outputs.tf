output "aws_region" {
  value = var.aws_region
}

output "app_url" {
  description = "Public entry point: web app at /, API at /api/* (HTTPS when a certificate is configured)."
  value = (
    var.acm_certificate_arn == null
    ? "http://${aws_lb.main.dns_name}"
    : "https://${aws_lb.main.dns_name}"
  )
}

output "alb_dns_name" {
  description = "DNS name of the load balancer."
  value       = aws_lb.main.dns_name
}

output "fastapi_ecr_url" {
  value = aws_ecr_repository.fastapi.repository_url
}

output "springboot_ecr_url" {
  value = aws_ecr_repository.springboot.repository_url
}

output "frontend_ecr_url" {
  value = aws_ecr_repository.frontend.repository_url
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "rds_endpoint" {
  description = "PostgreSQL endpoint (reachable only from ECS)."
  value       = aws_db_instance.postgres.endpoint
}

output "db_password_secret_arn" {
  description = "RDS-managed master credential secret. Read it with the AWS CLI, never from state."
  value       = aws_db_instance.postgres.master_user_secret[0].secret_arn
}

output "fastapi_discovery_name" {
  value = "fastapi.telco.local"
}

output "fastapi_service_name" {
  value = aws_ecs_service.fastapi.name
}

output "springboot_service_name" {
  value = aws_ecs_service.springboot.name
}

output "frontend_service_name" {
  value = aws_ecs_service.frontend.name
}
