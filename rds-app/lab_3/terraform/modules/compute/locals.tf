# ----------------------------------------------------------------
# COMPUTE — LOCALS
# ----------------------------------------------------------------

locals {
  name_prefix   = var.name_prefix
  bucket_suffix = random_id.object_storage_suffix.hex

  # ----------------------------------------------------------------
  # TEMPLATES — User Data & Agent Config
  # ----------------------------------------------------------------

  # Clinician application source is stored independently of infrastructure templates.
  app_assets = {
    for filename in ["app.py", "templates/index.html", "static/style.css", "static/app.js"] :
    filename => file("${path.module}/../../../app/${filename}")
  }

  # EC2 user data for app instances
  health_chart_user_data = templatefile(
    "${path.module}/templates/health-chart-user-data.sh.tpl",
    {
      region      = var.context.region,
      secret_id   = var.db_secret_arn,
      name_suffix = var.name_suffix
      app_assets  = local.app_assets
    }
  )

  # CloudWatch agent configuration
  cloudwatch_agent_config = templatefile(
    "${path.module}/templates/cloudwatch_agent_config.json.tpl",
    {
      name_suffix = var.name_suffix
    }
  )

  # ----------------------------------------------------------------
  # TLS — ACM Validation
  # ----------------------------------------------------------------

  # Convert set → list and select first validation option
  # Root + wildcard share validation → ensures deterministic plan
  # https://fivexl.io/blog/aws_acm_certificate/
  health_chart_certificate_validation_options = tolist(aws_acm_certificate.health_chart_cert.domain_validation_options)[0]
}