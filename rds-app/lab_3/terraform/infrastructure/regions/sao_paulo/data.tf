# ----------------------------------------------------------------
# SAO PAULO — DATA
# ----------------------------------------------------------------

# SSM Parameter Store Data - Health Chart Golden AMI
data "aws_ssm_parameter" "golden_health_chart" {
  name = "/golden-images/health-chart/latest"
}