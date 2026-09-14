# ----------------------------------------------------------------
# EDGE — OUTPUTS
# ----------------------------------------------------------------

# ----------------------------------------------------------------
# OUTPUTS — TLS (CloudFront ACM)
# ----------------------------------------------------------------

output "health_chart_cf_cert_domain_validation_options" {
  description = "CloudFront ACM validation options."
  value       = aws_acm_certificate.health_chart_cf_cert.domain_validation_options
}

output "health_chart_cf_cert_arn" {
  description = "CloudFront ACM certificate ARN."
  value       = aws_acm_certificate.health_chart_cf_cert.arn
}

# ----------------------------------------------------------------
# OUTPUTS — Application Access
# ----------------------------------------------------------------

output "application_url" {
  description = "Application HTTPS URL."

  value = {
    url = "https://${var.dns_context.fqdn}"
  }
}

# ----------------------------------------------------------------
# OUTPUTS — CloudFront (Control Plane)
# ----------------------------------------------------------------

output "cloudfront_distribution" {
  description = "CloudFront distribution details."

  value = {
    id             = aws_cloudfront_distribution.health_chart.id
    arn            = aws_cloudfront_distribution.health_chart.arn
    domain_name    = aws_cloudfront_distribution.health_chart.domain_name
    hosted_zone_id = aws_cloudfront_distribution.health_chart.hosted_zone_id
    status         = aws_cloudfront_distribution.health_chart.status
  }
}

output "cloudfront_tls" {
  description = "CloudFront TLS configuration."

  value = {
    certificate_arn          = aws_acm_certificate.health_chart_cf_cert.arn
    minimum_protocol_version = "TLSv1.2_2021"
    ssl_support_method       = "sni-only"
  }
}

# ----------------------------------------------------------------
# OUTPUTS — CloudFront (Public Endpoints)
# ----------------------------------------------------------------

output "cloudfront_endpoints" {
  description = "Public CloudFront endpoints."

  value = {
    apex_domain     = var.dns_context.root_domain
    subdomain       = var.dns_context.fqdn
    cloudfront_host = aws_cloudfront_distribution.health_chart.domain_name
  }
}

# ----------------------------------------------------------------
# OUTPUTS — CloudFront (Origin)
# ----------------------------------------------------------------

output "edge_auth_value" {
  description = "Edge auth header value."
  value       = var.edge_auth_value
}

output "cloudfront_origin" {
  description = "CloudFront origin configuration."

  value = {
    origin_domain          = "origin.${var.dns_context.root_domain}"
    origin_protocol_policy = "https-only"
  }
}

output "cloudfront_domain" {
  description = "CloudFront domain name."
  value       = aws_cloudfront_distribution.health_chart.domain_name
}