# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_db_parameter_group.lab_mysql_parameters
  to   = aws_db_parameter_group.health_chart_mysql_parameters
}

moved {
  from = aws_ssm_parameter.lab_mysql_db_name
  to   = aws_ssm_parameter.health_chart_mysql_db_name
}

moved {
  from = aws_ssm_parameter.lab_mysql_db_username
  to   = aws_ssm_parameter.health_chart_mysql_db_username
}

moved {
  from = aws_ssm_parameter.lab_mysql_db_host
  to   = aws_ssm_parameter.health_chart_mysql_db_host
}

moved {
  from = aws_ssm_parameter.lab_mysql_db_port
  to   = aws_ssm_parameter.health_chart_mysql_db_port
}

moved {
  from = aws_db_subnet_group.lab_mysql
  to   = aws_db_subnet_group.health_chart_mysql
}

moved {
  from = aws_db_instance.lab_mysql
  to   = aws_db_instance.health_chart_mysql
}

moved {
  from = aws_secretsmanager_secret.lab_rds_mysql
  to   = aws_secretsmanager_secret.health_chart_db_secret
}

moved {
  from = aws_secretsmanager_secret_version.lab_rds_mysql
  to   = aws_secretsmanager_secret_version.health_chart_db_secret
}
