# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_security_group.rds_app_asg
  to   = aws_security_group.health_chart_asg
}

moved {
  from = aws_vpc_security_group_egress_rule.allow_all_internal_outbound_ipv4_rds_app_asg
  to   = aws_vpc_security_group_egress_rule.allow_all_internal_outbound_ipv4_health_chart_asg
}

moved {
  from = aws_wafv2_web_acl.rds_app
  to   = aws_wafv2_web_acl.health_chart
}

moved {
  from = aws_wafv2_web_acl_logging_configuration.rds_app_waf_direct
  to   = aws_wafv2_web_acl_logging_configuration.health_chart_waf_direct
}

moved {
  from = aws_wafv2_web_acl_logging_configuration.rds_app_waf_firehose
  to   = aws_wafv2_web_acl_logging_configuration.health_chart_waf_firehose
}
