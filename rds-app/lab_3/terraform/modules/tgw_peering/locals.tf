# ----------------------------------------------------------------
# TRANSIT GATEWAY PEERING — LOCALS
# ----------------------------------------------------------------

locals {
  name_prefix   = var.name_prefix
  name_suffix   = var.name_suffix
  bucket_suffix = random_id.object_storage_suffix.hex

  # ----------------------------------------------------------------
  # (Reserved for future transformations)
  # ----------------------------------------------------------------

}