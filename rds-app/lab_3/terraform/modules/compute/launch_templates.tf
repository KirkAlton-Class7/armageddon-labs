# ----------------------------------------------------------------
# COMPUTE — Launch Templates (Health Chart ASG)
# ----------------------------------------------------------------

# Launch Template for Health Chart Auto Scaling Group
resource "aws_launch_template" "health_chart_asg" {
  provider = aws.regional

  name     = "${local.name_prefix}-health-chart-asg-lt"
  image_id = var.ami_id
  #image_id = data.aws_ssm_parameter.al2023.value  # Alternatively, use latest AL2023 AMI via SSM Parameter Store (From Aaron's code. Looks simpler)

  instance_type          = "t3.micro"
  vpc_security_group_ids = [var.health_chart_asg_sg_id]

  # EC2 counts decoded bytes; cloud-init detects and expands gzip user data.
  user_data = base64gzip(local.health_chart_user_data)

  lifecycle {
    precondition {
      condition     = length(base64gzip(local.health_chart_user_data)) <= 21844
      error_message = "Compressed application user data must fit within EC2's 16 KiB decoded limit. Reduce embedded assets before deployment."
    }
  }

  ebs_optimized                        = true
  instance_initiated_shutdown_behavior = "terminate"

  # Force Terraform to wait for role and policies to attach to instance profile before creating launch template and EC2 instances.

  iam_instance_profile {
    name = var.health_chart_instance_profile_name
  }

  monitoring {
    enabled = true
  }

  tag_specifications {
    resource_type = "instance"

    tags = {
      Name        = "health-chart-asg-instance"
      App         = "${var.context.app}"
      Environment = "${var.context.env}"
      Service     = "health-chart"
      Component   = "compute-ec2"
      Scope       = "frontend"
    }
  }
}