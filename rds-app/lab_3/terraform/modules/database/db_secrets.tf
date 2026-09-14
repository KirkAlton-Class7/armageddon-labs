# ----------------------------------------------------------------
# DATABASE — Credential Generation
# ----------------------------------------------------------------

# DB - Health Chart MySQL Password
resource "random_password" "db_password" {

  length           = 24
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

# ----------------------------------------------------------------
# SECURITY — Database Credentials (Secrets Manager)
# ----------------------------------------------------------------

# DB Secret - Health Chart MySQL
resource "aws_secretsmanager_secret" "health_chart_db_secret" {
  provider = aws.regional

  name                    = "lab/health-chart/mysql-${var.name_suffix}"
  recovery_window_in_days = 0

  tags = merge(
    {
      Name         = "health-chart-mysql"
      Component    = "security"
      AppComponent = "credentials"
      DataClass    = "confidential"
    },
    var.context.tags
  )
}

# ----------------------------------------------------------------
# SECURITY — Secret Version (Secrets Manager)
# ----------------------------------------------------------------

# DB Secret Contents - Health Chart MySQL
resource "aws_secretsmanager_secret_version" "health_chart_db_secret" {
  provider = aws.regional

  secret_id = aws_secretsmanager_secret.health_chart_db_secret.id

  secret_string = jsonencode({
    username = local.db_credentials.username
    password = local.db_credentials.password
    host     = aws_db_instance.health_chart_mysql.address
    port     = local.db_port
  })
}