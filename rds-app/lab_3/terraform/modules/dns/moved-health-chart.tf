# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_route53_record.rds_app_origin_to_alb
  to   = aws_route53_record.health_chart_origin_to_alb
}
