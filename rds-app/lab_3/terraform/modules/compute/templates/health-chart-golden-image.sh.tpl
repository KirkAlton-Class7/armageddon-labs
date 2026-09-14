#!/bin/bash
# Bake a clean Amazon Linux 2023 builder after copying this checkout's app/ tree.
# Usage: sudo bash health-chart-golden-image.sh.tpl /path/to/app
set -euo pipefail
umask 022

if [[ $# -ne 1 || ! -d "$1" ]]; then
  echo "Usage: sudo bash $0 /path/to/health-chart/app" >&2
  exit 2
fi
if [[ -e /opt/health-chart ]]; then
  echo "Use a clean AMI builder: /opt/health-chart already exists." >&2
  exit 1
fi
app_source_dir=$(realpath "$1")

dnf update -y
dnf install -y mariadb105 amazon-cloudwatch-agent python3-pip
install -d -m 755 /opt/aws/amazon-cloudwatch-agent/logs /opt/health-chart

# Copy only deployable files. Hash format must match compute/locals.tf exactly:
# sorted relative paths, each followed by ':' and its SHA256, joined by '\n'
# with no trailing newline. Documentation, local databases and secrets are excluded.
app_source_sha256=$(python3 - "$app_source_dir" /opt/health-chart <<'PY'
import hashlib
from pathlib import Path
import shutil
import sys

source, target = map(Path, sys.argv[1:])
template_extensions = {".html", ".jinja", ".jinja2"}
static_extensions = {".css", ".js", ".mjs", ".svg", ".ico", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".woff", ".woff2", ".ttf"}
files = set(source.glob("*.py")) | {source / "requirements.txt"}
for directory, extensions in (("templates", template_extensions), ("static", static_extensions)):
    base = source / directory
    if base.is_symlink():
        raise SystemExit("Runtime source directories must not be symlinks.")
    for path in base.rglob("*"):
        relative = path.relative_to(source)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        if path.is_symlink():
            raise SystemExit("Runtime source must not contain symlinks: " + str(relative))
        if path.is_file() and path.suffix.lower() in extensions:
            files.add(path)
files = {path for path in files if not path.name.startswith(".")}
for required in ("app.py", "requirements.txt", "templates/index.html"):
    if source / required not in files:
        raise SystemExit("Missing required application source: " + required)
manifest = []
for path in sorted(files, key=lambda item: item.relative_to(source).as_posix()):
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Runtime source must be a regular file: " + str(path))
    relative = path.relative_to(source).as_posix()
    destination = target / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, destination)
    destination.chmod(0o644)
    manifest.append(relative + ":" + hashlib.sha256(destination.read_bytes()).hexdigest())
print(hashlib.sha256("\n".join(manifest).encode("utf-8")).hexdigest())
PY
)

python3 -m venv /opt/health-chart/venv
/opt/health-chart/venv/bin/pip install -r /opt/health-chart/requirements.txt
# Publish the release marker only after the source and dependencies are ready.
printf '%s\n' "$app_source_sha256" >/opt/health-chart/.source-sha256
chmod 444 /opt/health-chart/.source-sha256
chown -R root:root /opt/health-chart
printf 'Health Chart source release: %s\n' "$app_source_sha256"
# Do not run the app, seed charts, or copy AWS credentials/database files before capture.
