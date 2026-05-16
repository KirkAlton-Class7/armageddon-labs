# ----------------------------------------------------------------
# SAO PAULO — DATA
# ----------------------------------------------------------------

# SSM Parameter Store Data - RDS App Golden AMI
data "aws_ssm_parameter" "golden_rds_app" {
  name = "/golden-images/rds-app/latest"
}