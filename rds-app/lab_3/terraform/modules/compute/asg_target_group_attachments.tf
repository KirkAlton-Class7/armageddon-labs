# ----------------------------------------------------------------
# LOAD BALANCING — Target Group Attachments (ASG)
# ----------------------------------------------------------------

# Already attached in ASG. Redundant. Consider Removing.

# ALB Target Group Attachment
# Create a new ALB Target Group attachment
resource "aws_autoscaling_attachment" "health_chart_asg_tg_attachment" {
  provider = aws.regional

  autoscaling_group_name = aws_autoscaling_group.health_chart_asg.id
  lb_target_group_arn    = aws_lb_target_group.health_chart_asg_tg.arn
}