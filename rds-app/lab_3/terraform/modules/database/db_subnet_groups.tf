# ----------------------------------------------------------------
# DATABASE — Subnet Groups (Private Data Tier)
# ----------------------------------------------------------------

resource "aws_db_subnet_group" "health_chart_mysql" {
  provider = aws.regional

  name       = "${local.name_prefix}-health-chart-mysql-subnet-group"
  subnet_ids = var.private_data_subnet_ids

  tags = merge(
    {
      Name = "health-chart-db-subnet-group"
    },
    var.private_data_subnet_tags,
    var.context.tags
  )
}