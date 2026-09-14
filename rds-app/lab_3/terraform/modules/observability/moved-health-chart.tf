# Preserve existing state addresses during the Health Chart rename.

moved {
  from = aws_cloudwatch_log_metric_filter.rds_app_to_lab_mysql_connection_failure
  to   = aws_cloudwatch_log_metric_filter.health_chart_to_health_chart_mysql_connection_failure
}

moved {
  from = aws_cloudwatch_metric_alarm.rds_app_to_lab_mysql_connection_failure
  to   = aws_cloudwatch_metric_alarm.health_chart_to_health_chart_mysql_connection_failure
}

moved {
  from = aws_cloudwatch_log_metric_filter.lab_mysql_auth_failure
  to   = aws_cloudwatch_log_metric_filter.health_chart_mysql_auth_failure
}

moved {
  from = aws_cloudwatch_metric_alarm.alarm_lab_mysql_auth_failure
  to   = aws_cloudwatch_metric_alarm.alarm_health_chart_mysql_auth_failure
}

moved {
  from = aws_cloudwatch_metric_alarm.rds_app_alb_target_5xx_alarm
  to   = aws_cloudwatch_metric_alarm.health_chart_alb_target_5xx_alarm
}

moved {
  from = aws_cloudwatch_dashboard.rds_app_dashboard
  to   = aws_cloudwatch_dashboard.health_chart_dashboard
}

moved {
  from = aws_cloudwatch_log_group.rds_app_alb_server_error
  to   = aws_cloudwatch_log_group.health_chart_alb_server_error
}

moved {
  from = aws_s3_bucket_policy.rds_app_alb_logs
  to   = aws_s3_bucket_policy.health_chart_alb_logs
}

moved {
  from = aws_sns_topic.lab_mysql_auth_failure_alert
  to   = aws_sns_topic.health_chart_mysql_auth_failure_alert
}

moved {
  from = aws_sns_topic_subscription.lab_mysql_auth_failure_email_alert
  to   = aws_sns_topic_subscription.health_chart_mysql_auth_failure_email_alert
}

moved {
  from = aws_sns_topic.rds_app_alb_server_error_alert
  to   = aws_sns_topic.health_chart_alb_server_error_alert
}
