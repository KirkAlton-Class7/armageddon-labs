# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_iam_role.rds_app
  to   = aws_iam_role.health_chart
}

moved {
  from = aws_iam_instance_profile.rds_app
  to   = aws_iam_instance_profile.health_chart
}
