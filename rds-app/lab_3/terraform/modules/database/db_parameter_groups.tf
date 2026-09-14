# ----------------------------------------------------------------
# DATABASE — Parameter Groups (MySQL 8.0)
# ----------------------------------------------------------------

# Custom Parameter Groups - Health Chart MySQL DB
resource "aws_db_parameter_group" "health_chart_mysql_parameters" {
  provider = aws.regional

  name   = "${var.name_prefix}-health-chart-mysql-parameters-${var.context.env}"
  family = "mysql8.0"

  parameter {
    name  = "log_output"
    value = "FILE" # Valid values for MySQL are: TABLE (on db), FILE (log file), NONE
  }

  parameter {
    name  = "general_log"
    value = "1"
  }

  parameter {
    name  = "log_error_verbosity"
    value = "3" # Value 3 outputs ERROR, WARNING and INFORMATION to error logs
  }

  tags = merge(
    {
      Name        = "health-chart-mysql-parameters"
      App         = "${var.context.app}"
      Environment = "${var.context.env}"
      Component   = "db-parameters"
      Scope       = "logging"
      Engine      = var.db_engine
      DataClass   = "confidential"
    },
    var.context.tags
  )
}