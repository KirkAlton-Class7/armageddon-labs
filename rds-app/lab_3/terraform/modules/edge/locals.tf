# ----------------------------------------------------------------
# EDGE — LOCALS
# ----------------------------------------------------------------

locals {
  name_prefix   = var.name_prefix
  name_suffix   = var.name_suffix
  bucket_suffix = random_id.object_storage_suffix.hex

  # ----------------------------------------------------------------
  # TLS — ACM Validation (CloudFront)
  # ----------------------------------------------------------------
  # Convert set → list and select first validation option (root/wildcard share validation)
  # Ensures deterministic plan without dynamic for_each
  # https://fivexl.io/blog/aws_acm_certificate/

  health_chart_cf_certificate_validation_options = tolist(aws_acm_certificate.health_chart_cf_cert.domain_validation_options)[0]
}