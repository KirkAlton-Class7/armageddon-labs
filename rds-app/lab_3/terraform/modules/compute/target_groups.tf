# ----------------------------------------------------------------
# LOAD BALANCING — ASG Target Group
# ----------------------------------------------------------------

# Target Group Configurations

# Health Chart ASG Target Group
resource "aws_lb_target_group" "health_chart_asg_tg" {
  provider = aws.regional

  name        = "${substr(local.name_prefix, 0, 22)}-tg-${var.name_suffix}"
  target_type = "instance"
  protocol    = "HTTP"
  port        = 80
  vpc_id      = var.vpc_id

  load_balancing_algorithm_type     = "round_robin"
  load_balancing_cross_zone_enabled = true

  # Health Check Configuration
  health_check {
    enabled             = true
    healthy_threshold   = 3
    interval            = 30
    path                = "/health"
    protocol            = "HTTP"
    port                = "80"
    timeout             = 6
    unhealthy_threshold = 3
  }

  tags = {
    Name        = "health-chart-asg-tg"
    App         = "${var.context.app}"
    Environment = "${var.context.env}"
    Service     = "health-chart"
    Component   = "load-balancing"
    Scope       = "frontend"
  }
}