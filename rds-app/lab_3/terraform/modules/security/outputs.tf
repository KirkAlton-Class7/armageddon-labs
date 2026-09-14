# ----------------------------------------------------------------
# SECURITY — OUTPUTS
# ----------------------------------------------------------------

# ----------------------------------------------------------------
# OUTPUTS — Security Groups
# ----------------------------------------------------------------

output "health_chart_asg_sg_id" {
  description = "ASG security group ID."
  value       = aws_security_group.health_chart_asg.id
}

output "alb_origin_sg_id" {
  description = "ALB origin security group ID."
  value       = aws_security_group.alb_origin.id
}

output "private_db_sg_id" {
  description = "Database security group ID."
  value       = aws_security_group.private_db.id
}

# ----------------------------------------------------------------
# OUTPUTS — Logging Configuration
# ----------------------------------------------------------------

output "enable_direct_service_log_delivery" {
  description = "Direct service log delivery flag."
  value       = var.enable_direct_service_log_delivery
}

# ----------------------------------------------------------------
# OUTPUTS — WAF Summary
# ----------------------------------------------------------------

output "waf_info" {
  description = "WAF Web ACL details."

  value = var.create_waf ? {
    name  = aws_wafv2_web_acl.health_chart[0].name
    arn   = aws_wafv2_web_acl.health_chart[0].arn
    scope = aws_wafv2_web_acl.health_chart[0].scope

    rules = [
      for rule in aws_wafv2_web_acl.health_chart[0].rule : {
        name     = rule.name
        priority = rule.priority
        metric   = rule.visibility_config[0].metric_name
        managed_rule_group = try(
          rule.statement[0].managed_rule_group_statement[0].name,
          null
        )
      }
    ]
  } : null
}

# ----------------------------------------------------------------
# OUTPUTS — WAF Identifiers
# ----------------------------------------------------------------

output "health_chart_waf_arn" {
  description = "WAF ARN."
  value       = var.create_waf ? aws_wafv2_web_acl.health_chart[0].arn : null
}

output "health_chart_waf_id" {
  description = "WAF ID."
  value       = var.create_waf ? aws_wafv2_web_acl.health_chart[0].id : null
}

output "health_chart_waf_name" {
  description = "WAF name."
  value       = var.create_waf ? aws_wafv2_web_acl.health_chart[0].name : null
}

output "health_chart_waf_capacity" {
  description = "WAF capacity units."
  value       = var.create_waf ? aws_wafv2_web_acl.health_chart[0].capacity : null
}