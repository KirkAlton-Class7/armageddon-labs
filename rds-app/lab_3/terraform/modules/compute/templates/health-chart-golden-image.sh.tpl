#!/bin/bash
# Run on an Amazon Linux 2023 AMI builder with internet access, then create an AMI.
# New Health Chart instances require this virtual environment; old AMIs lack it.
set -euo pipefail

dnf update -y
dnf install -y mariadb105 amazon-cloudwatch-agent python3-pip
install -d /opt/aws/amazon-cloudwatch-agent/logs /opt/health-chart
python3 -m venv /opt/health-chart/venv
/opt/health-chart/venv/bin/pip install \
  'Flask>=3.1,<4' 'PyMySQL>=1.1,<2' 'boto3>=1.35,<2' 'gunicorn>=23,<24'
# Keep versions aligned with app/requirements.txt. Never bake DB credentials into an AMI.
