# ----------------------------------------------------------------
# DATABASE — Helper Resources (Credential Generation)
# ----------------------------------------------------------------

# DB Helper Resources
resource "random_password" "db_password" { # local.db_credentials.password
  length           = 20
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

# ----------------------------------------------------------------
# DATABASE — RDS Instance (Lab Mysql)
# ----------------------------------------------------------------

# DB - Lab-MySQL
resource "aws_db_instance" "lab_mysql" {
  identifier             = "${local.name_prefix}-lab-mysql-${local.name_suffix}"
  db_subnet_group_name   = aws_db_subnet_group.lab_mysql.name
  vpc_security_group_ids = [local.private_db_sg_id]

  engine            = "mysql"
  engine_version    = "8.0"
  instance_class    = "db.t3.micro"
  allocated_storage = 10

  username = local.db_credentials.username
  password = local.db_credentials.password

  enabled_cloudwatch_logs_exports = ["audit", "error", "general", "iam-db-auth-error"]
  monitoring_interval             = 60
  monitoring_role_arn             = aws_iam_role.rds_enhanced_monitoring_role.arn

  parameter_group_name = aws_db_parameter_group.lab_mysql_parameters.name
  skip_final_snapshot  = true

  tags = {
    Name        = "lab-mysql"
    App         = "${local.app}"
    Environment = "${local.env}"
    Service     = "post-notes"
    Component   = "data-db"
    Scope       = "backend"
    Engine      = "mysql"
    DataClass   = "confidential"
  }
}
