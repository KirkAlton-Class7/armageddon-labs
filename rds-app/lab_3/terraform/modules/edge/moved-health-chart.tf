# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_acm_certificate.rds_app_cf_cert
  to   = aws_acm_certificate.health_chart_cf_cert
}

moved {
  from = aws_route53_record.rds_app_cf_cert_validation
  to   = aws_route53_record.health_chart_cf_cert_validation
}

moved {
  from = aws_acm_certificate_validation.rds_app_cf_cert
  to   = aws_acm_certificate_validation.health_chart_cf_cert
}

moved {
  from = aws_cloudfront_distribution.rds_app
  to   = aws_cloudfront_distribution.health_chart
}

moved {
  from = aws_route53_record.rds_app_apex_to_cloudfront
  to   = aws_route53_record.health_chart_apex_to_cloudfront
}

moved {
  from = aws_route53_record.rds_app_subdomain_to_cloudfront
  to   = aws_route53_record.health_chart_subdomain_to_cloudfront
}
