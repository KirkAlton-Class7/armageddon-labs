# ----------------------------------------------------------------
# LOAD BALANCING — ALB Listeners (Health Chart Public ALB)
# ----------------------------------------------------------------

# HTTP Listener on Port 80 - Redirects to HTTPS on Port 443
resource "aws_lb_listener" "health_chart_http_80" {
  load_balancer_arn = aws_lb.health_chart_public_alb.arn
  protocol          = "HTTP"
  port              = "80"

  tags = {
    Name        = "health-chart-http-80-listener"
    Component   = "load-balancing"
    Environment = "${var.context.env}"
    Service     = "health-chart"
  }

  default_action {
    type = "redirect"

    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
  # depends_on = [
  #   aws_acm_certificate_validation.health_chart_cert
  #   ]
}

# HTTPS Listener on Port 443 - Forwards to Health Chart ASG Target Group
resource "aws_lb_listener" "health_chart_https_443" {
  load_balancer_arn = aws_lb.health_chart_public_alb.arn
  protocol          = "HTTPS"
  port              = 443
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06" # Newer SSL Policy. ELBSecurityPolicy-2016-08 is outdated; legacy support"
  certificate_arn   = aws_acm_certificate.health_chart_cert.arn

  tags = {
    Name        = "health-chart-https-443-listener"
    Component   = "load-balancing"
    Environment = "${var.context.env}"
    Service     = "health-chart"
  }

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.health_chart_asg_tg.arn
  }
}

# ----------------------------------------------------------------
# LOAD BALANCING — ALB Listener Rules (Origin Protection)
# ----------------------------------------------------------------

# Allow Rule - Valid Edge Auth Header
resource "aws_lb_listener_rule" "accept_edge_auth" {
  listener_arn = aws_lb_listener.health_chart_https_443.arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.health_chart_asg_tg.arn
  }

  condition {
    http_header {
      http_header_name = var.edge_auth_header_name
      values           = [var.edge_auth_value]
    }
  }
}

# Default Deny - Block Direct Origin Access
resource "aws_lb_listener_rule" "default_deny" {
  listener_arn = aws_lb_listener.health_chart_https_443.arn
  priority     = 99

  action {
    type = "fixed-response"

    fixed_response {
      content_type = "text/plain"
      message_body = "Forbidden"
      status_code  = "403"
    }
  }

  condition {
    path_pattern { values = ["/*"] }
  }
}