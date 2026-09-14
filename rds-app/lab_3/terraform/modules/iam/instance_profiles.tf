# ----------------------------------------------------------------
# IAM — Instance Profiles
# ----------------------------------------------------------------

# Instance Profile - Health Chart
resource "aws_iam_instance_profile" "health_chart" {
  provider = aws.regional

  name = "${local.name_prefix}-health-chart-instance-profile"
  role = aws_iam_role.health_chart.name

  tags = {
    Name        = "health-chart-instance-profile"
    Component   = "iam"
    AccessLevel = "read-and-write"
    Service     = "ec2"
    Scope       = "health-chart"
  }
}