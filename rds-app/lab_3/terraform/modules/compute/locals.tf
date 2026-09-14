# ----------------------------------------------------------------
# COMPUTE — LOCALS
# ----------------------------------------------------------------

locals {
  name_prefix   = var.name_prefix
  bucket_suffix = random_id.object_storage_suffix.hex

  # ----------------------------------------------------------------
  # TEMPLATES — User Data & Agent Config
  # ----------------------------------------------------------------

  # Must match the Golden AMI builder's explicit runtime-file allowlist.
  app_source_dir = "${path.module}/../../../app"
  app_source_candidates = setunion(
    fileset(local.app_source_dir, "*.py"),
    fileset(local.app_source_dir, "templates/**"),
    fileset(local.app_source_dir, "static/**"),
    toset(["requirements.txt"]),
  )
  app_source_files = sort([
    for filename in local.app_source_candidates : filename
    if !anytrue([for part in split("/", filename) : startswith(part, ".") || part == "__pycache__"]) && (
      filename == "requirements.txt" ||
      (!strcontains(filename, "/") && endswith(filename, ".py")) ||
      (startswith(filename, "templates/") && contains(["html", "jinja", "jinja2"], lower(element(reverse(split(".", filename)), 0)))) ||
      (startswith(filename, "static/") && contains(["css", "js", "mjs", "svg", "ico", "png", "jpg", "jpeg", "webp", "avif", "gif", "woff", "woff2", "ttf"], lower(element(reverse(split(".", filename)), 0))))
    )
  ])
  # No trailing newline: the AMI builder uses the same sorted path:hash lines.
  app_source_sha256 = sha256(join("\n", [
    for filename in local.app_source_files : "${filename}:${filesha256("${local.app_source_dir}/${filename}")}"
  ]))

  # EC2 user data for app instances
  health_chart_user_data = templatefile(
    "${path.module}/templates/health-chart-user-data.sh.tpl",
    {
      region        = var.context.region,
      secret_id     = var.db_secret_arn,
      name_suffix   = var.name_suffix
      source_sha256 = local.app_source_sha256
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