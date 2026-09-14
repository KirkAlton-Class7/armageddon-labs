# ----------------------------------------------------------------
# TGW CONNECTIONS BACKEND — Terraform Backend Configuration (S3)
# ----------------------------------------------------------------
# Uses platform-managed bootstrap infrastructure (S3 backend and lockfile).

terraform {
  backend "s3" {
    bucket       = "theowaf-class7-kirk"
    key          = "armageddon/lab-3/dev/tgw-connections/terraform.tfstate"
    region       = "us-west-2"
    use_lockfile = true
    encrypt      = true # Always explicitly declare encryption, even if already applied on platform.
  }
}