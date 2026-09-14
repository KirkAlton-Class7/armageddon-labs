# ----------------------------------------------------------------
# COMPUTE — OUTPUTS
# ----------------------------------------------------------------

# ----------------------------------------------------------------
# OUTPUTS — TLS (ACM)
# ----------------------------------------------------------------

output "health_chart_cert_arn" {
  description = "ACM certificate ARN (ALB)."
  value       = aws_acm_certificate.health_chart_cert.arn
}

# ----------------------------------------------------------------
# OUTPUTS — Load Balancer
# ----------------------------------------------------------------

output "alb_dns_name" {
  description = "ALB DNS name."
  value       = aws_lb.health_chart_public_alb.dns_name
}

output "alb_zone_id" {
  description = "ALB hosted zone ID."
  value       = aws_lb.health_chart_public_alb.zone_id
}

output "alb_listeners" {
  description = "ALB listener ports."
  value = {
    http  = aws_lb_listener.health_chart_http_80.port
    https = aws_lb_listener.health_chart_https_443.port
  }
}

# ----------------------------------------------------------------
# OUTPUTS — Target Group
# ----------------------------------------------------------------

output "health_chart_asg_tg_arn" {
  description = "ASG target group ARN."
  value       = aws_lb_target_group.health_chart_asg_tg.arn
}

output "health_chart_asg_tg_arn_suffix" {
  description = "Target group ARN suffix."
  value       = aws_lb_target_group.health_chart_asg_tg.arn_suffix
}

output "health_chart_asg_tg_name" {
  description = "Target group name."
  value       = aws_lb_target_group.health_chart_asg_tg.name
}

output "health_chart_asg_tg_id" {
  description = "Target group ID."
  value       = aws_lb_target_group.health_chart_asg_tg.id
}

# ----------------------------------------------------------------
# OUTPUTS — ALB
# ----------------------------------------------------------------

output "health_chart_public_alb_arn" {
  description = "ALB ARN."
  value       = aws_lb.health_chart_public_alb.arn
}

output "health_chart_public_alb_arn_suffix" {
  description = "ALB ARN suffix."
  value       = aws_lb.health_chart_public_alb.arn_suffix
}

output "health_chart_public_alb_dns_name" {
  description = "ALB DNS name."
  value       = aws_lb.health_chart_public_alb.dns_name
}

output "health_chart_public_alb_zone_id" {
  description = "ALB hosted zone ID."
  value       = aws_lb.health_chart_public_alb.zone_id
}

output "health_chart_public_alb_id" {
  description = "ALB ID."
  value       = aws_lb.health_chart_public_alb.id
}

output "health_chart_public_alb_name" {
  description = "ALB name."
  value       = aws_lb.health_chart_public_alb.name
}

# ----------------------------------------------------------------
# OUTPUTS — Auto Scaling Group
# ----------------------------------------------------------------

output "health_chart_asg_name" {
  description = "ASG name."
  value       = aws_autoscaling_group.health_chart_asg.name
}

output "health_chart_asg_arn" {
  description = "ASG ARN."
  value       = aws_autoscaling_group.health_chart_asg.arn
}

output "health_chart_asg_id" {
  description = "ASG ID."
  value       = aws_autoscaling_group.health_chart_asg.id
}

output "health_chart_asg_desired_capacity" {
  description = "ASG desired capacity."
  value       = aws_autoscaling_group.health_chart_asg.desired_capacity
}

output "health_chart_asg_min_size" {
  description = "ASG minimum size."
  value       = aws_autoscaling_group.health_chart_asg.min_size
}

output "health_chart_asg_max_size" {
  description = "ASG maximum size."
  value       = aws_autoscaling_group.health_chart_asg.max_size
}