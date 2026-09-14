# ----------------------------------------------------------------
# DNS — LOCALS
# ----------------------------------------------------------------

locals {
  name_prefix   = var.name_prefix
  name_suffix   = var.name_suffix
  bucket_suffix = random_id.object_storage_suffix.hex

  # ----------------------------------------------------------------
  # DNS — Route53 Zone Resolution
  # ----------------------------------------------------------------
  # Tries Terraform-managed hosted zone first.
  # Falls back to existing zone via data source.

  route53_zone_id = coalesce(
    try(aws_route53_zone.terraform_managed_zone[0].zone_id, null),
    data.aws_route53_zone.health_chart_zone[0].zone_id,
    null
  )
}