resource "aws_lb" "main" {
  name               = "${local.name_prefix}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id
}

resource "aws_lb_target_group" "springboot" {
  name        = "${local.name_prefix}-api-tg"
  port        = 8080
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    path                = "/actuator/health"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 5
  }
}

resource "aws_lb_target_group" "frontend" {
  name        = "${local.name_prefix}-web-tg"
  port        = 8080
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    path                = "/healthz"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 5
  }
}

# HTTPS is enabled only when an externally supplied ACM certificate exists.
resource "aws_lb_listener" "https" {
  count = var.acm_certificate_arn == null ? 0 : 1

  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.acm_certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.frontend.arn
  }
}

# Without a certificate the ALB serves plain HTTP (demo only; restricted to
# allowed_ingress_cidr, see the precondition below).
resource "aws_lb_listener" "http_forward" {
  count = var.acm_certificate_arn == null ? 1 : 0

  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.frontend.arn
  }

  lifecycle {
    precondition {
      condition     = var.allow_insecure_open_http || var.allowed_ingress_cidr != "0.0.0.0/0"
      error_message = "Plain HTTP is open to the whole internet and HTTP Basic sends the username and password in clear text. Set allowed_ingress_cidr to your own IP (x.x.x.x/32), configure acm_certificate_arn, or set allow_insecure_open_http = true knowing only throwaway credentials are used."
    }
  }
}

# With a certificate, port 80 only redirects to HTTPS.
resource "aws_lb_listener" "http_redirect" {
  count = var.acm_certificate_arn == null ? 0 : 1

  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "redirect"

    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

locals {
  # The listener that carries application traffic (HTTPS when a certificate
  # exists, plain HTTP otherwise).
  app_listener_arn = one(concat(
    aws_lb_listener.https[*].arn,
    aws_lb_listener.http_forward[*].arn,
  ))
}

# The ALB sends /api/* straight to Spring Boot; everything else (the SPA and
# /model-info/) goes to the frontend through the listener default action.
resource "aws_lb_listener_rule" "api" {
  listener_arn = local.app_listener_arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.springboot.arn
  }

  condition {
    path_pattern {
      values = ["/api/*"]
    }
  }
}
