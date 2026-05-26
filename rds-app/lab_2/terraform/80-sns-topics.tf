# ----------------------------------------------------------------
# ALERTING — SNS Topics (Database Availability)
# ----------------------------------------------------------------

# RDS Failure Alert
resource "aws_sns_topic" "rds_failure_alert" {
  name = "${local.name_prefix}-rds-failure-alert"

  tags = {
    Name        = "rds-failure-alert"
    App         = "${local.app}"
    Environment = "${local.env}"
    Component   = "alert-db"
    Scope       = "monitoring-availability"
    Severity    = "high"
  }
}

# Email Subscription - RDS Failure Alert
resource "aws_sns_topic_subscription" "rds_failure_email_alert" {
  topic_arn = aws_sns_topic.rds_failure_alert.arn
  protocol  = "email"
  endpoint  = "email@icloud.com" # Replace with your email address
}


# ----------------------------------------------------------------
# ALERTING — SNS Topics (Application → Database Connectivity)
# ----------------------------------------------------------------

# RDS App to RDS Connection Failure Alert
resource "aws_sns_topic" "app_to_rds_connection_failure_alert" {
  name = "${local.name_prefix}-app-to-rds-connection-failure-alert"

  tags = {
    Name        = "app-to-rds-connection-failure-alert"
    App         = "${local.app}"
    Environment = "${local.env}"
    Component   = "alert-db"
    Scope       = "monitoring-connectivity"
    Severity    = "medium"
  }
}

# Email Subscription - App to RDS Connection Failure Alert
resource "aws_sns_topic_subscription" "app_to_rds_connection_failure_email_alert" {
  topic_arn = aws_sns_topic.app_to_rds_connection_failure_alert.arn
  protocol  = "email"
  endpoint  = "email@icloud.com" # Replace with your email address
}


# ----------------------------------------------------------------
# ALERTING — SNS Topics (Database Authentication)
# ----------------------------------------------------------------

# Lab MySQL DB Auth Failure Alert
resource "aws_sns_topic" "lab_mysql_auth_failure_alert" {
  name = "${local.name_prefix}-lab-mysql-auth-failure-alert"

  tags = {
    Name        = "lab-mysql-auth-failure-alert"
    App         = "${local.app}"
    Environment = "${local.env}"
    Component   = "alert-db"
    Scope       = "monitoring-login"
    Severity    = "medium"
  }
}

# Email Subscription - Lab MySQL DB Auth Failure Alert
resource "aws_sns_topic_subscription" "lab_mysql_auth_failure_email_alert" {
  topic_arn = aws_sns_topic.lab_mysql_auth_failure_alert.arn
  protocol  = "email"
  endpoint  = "email@icloud.com" # Replace with your email address
}


# ----------------------------------------------------------------
# ALERTING — SNS Topics (Application Load Balancer Errors)
# ----------------------------------------------------------------

# RDS App ALB Server Error Alert
resource "aws_sns_topic" "rds_app_alb_server_error_alert" {
  name = "${local.name_prefix}-rds-app-alb-server-error-alert"

  tags = {
    Name        = "rds-app-alb-server-error-alert"
    App         = "${local.app}"
    Environment = "${local.env}"
    Component   = "alert-alb"
    Scope       = "monitoring-backend"
    Severity    = "high"
  }
}

# Email Subscription - RDS App ALB Server Error Alert
resource "aws_sns_topic_subscription" "app_alb_server_error_email_alert" {
  topic_arn = aws_sns_topic.rds_app_alb_server_error_alert.arn
  protocol  = "email"
  endpoint  = "email@icloud.com" # Replace with your email address
}