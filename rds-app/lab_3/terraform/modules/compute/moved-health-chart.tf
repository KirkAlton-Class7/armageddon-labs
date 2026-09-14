# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_acm_certificate.rds_app_cert
  to   = aws_acm_certificate.health_chart_cert
}

moved {
  from = aws_route53_record.rds_app_cert_validation
  to   = aws_route53_record.health_chart_cert_validation
}

moved {
  from = aws_acm_certificate_validation.rds_app_cert
  to   = aws_acm_certificate_validation.health_chart_cert
}

moved {
  from = aws_lb.rds_app_public_alb
  to   = aws_lb.health_chart_public_alb
}

moved {
  from = aws_lb_listener.rds_app_http_80
  to   = aws_lb_listener.health_chart_http_80
}

moved {
  from = aws_lb_listener.rds_app_https_443
  to   = aws_lb_listener.health_chart_https_443
}

moved {
  from = aws_autoscaling_group.rds_app_asg
  to   = aws_autoscaling_group.health_chart_asg
}

moved {
  from = aws_autoscaling_policy.rds_app_asg
  to   = aws_autoscaling_policy.health_chart_asg
}

moved {
  from = aws_autoscaling_attachment.rds_app_asg_tg_attachment
  to   = aws_autoscaling_attachment.health_chart_asg_tg_attachment
}

moved {
  from = aws_launch_template.rds_app_asg
  to   = aws_launch_template.health_chart_asg
}

moved {
  from = aws_lb_target_group.rds_app_asg_tg
  to   = aws_lb_target_group.health_chart_asg_tg
}
