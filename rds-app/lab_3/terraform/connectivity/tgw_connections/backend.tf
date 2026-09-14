# ----------------------------------------------------------------
# TGW CONNECTIONS BACKEND — Terraform Backend Configuration (S3)
# ----------------------------------------------------------------
# Uses platform-managed bootstrap infrastructure (S3 backend and lockfile).

terraform {
  backend "s3" {
    bucket       = "kirkdevsecops-terraform-state"
    key          = "rds-app/dev/tgw-connections/terraform.tfstate" # Retain for existing state; change only with an explicit backend migration.
    region       = "us-west-2"
    use_lockfile = true
    encrypt      = true # Always explicitly declare encryption, even if already applied on platform.
  }
}