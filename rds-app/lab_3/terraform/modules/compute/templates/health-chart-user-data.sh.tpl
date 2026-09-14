#!/bin/bash
set -euo pipefail

install -d /opt/aws/amazon-cloudwatch-agent/logs /opt/health-chart/templates /opt/health-chart/static

%{ for filename, content in app_assets ~}
cat >'/opt/health-chart/${filename}' <<'HEALTH_CHART_ASSET'
${content}
HEALTH_CHART_ASSET
%{ endfor ~}

test -x /opt/health-chart/venv/bin/gunicorn
id health-chart >/dev/null 2>&1 || useradd --system --home-dir /opt/health-chart --shell /sbin/nologin health-chart
chmod -R a+rX /opt/health-chart

cat >/etc/sysconfig/health-chart <<EOF
AWS_REGION=${region}
SECRET_ID=${secret_id}
EOF
chmod 600 /etc/sysconfig/health-chart

cat >/etc/systemd/system/health-chart.service <<'SERVICE'
[Unit]
Description=Health Chart synthetic clinician workspace
Wants=network-online.target
After=network-online.target

[Service]
User=health-chart
Group=health-chart
WorkingDirectory=/opt/health-chart
EnvironmentFile=/etc/sysconfig/health-chart
ExecStartPre=/opt/health-chart/venv/bin/python /opt/health-chart/app.py --init-db --seed-demo
ExecStart=/opt/health-chart/venv/bin/gunicorn --workers 2 --bind 0.0.0.0:80 --error-logfile - app:create_app()
AmbientCapabilities=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
Restart=on-failure
RestartSec=5
TimeoutStartSec=300

[Install]
WantedBy=multi-user.target
SERVICE

systemctl disable --now rdsapp.service 2>/dev/null || true
systemctl daemon-reload
systemctl enable --now health-chart.service

/opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config -m ec2 \
  -c ssm:/health-chart/cloudwatch-agent/config-${name_suffix} -s
systemctl enable amazon-cloudwatch-agent
