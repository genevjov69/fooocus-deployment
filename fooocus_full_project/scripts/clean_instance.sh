#!/usr/bin/env bash
set -euo pipefail

if [ -f "./config.env" ]; then
  export $(grep -v '^#' ./config.env | xargs)
fi
ROOT="${ROOT:-/workspace/fooocus-proj}"

supervisorctl stop all || true
rm -f /etc/supervisor/conf.d/fooocus.conf /etc/supervisor/conf.d/dashboard.conf /etc/supervisor/conf.d/minio.conf /etc/supervisor/conf.d/nginx.conf || true
supervisorctl reread || true
supervisorctl update || true
rm -rf "$ROOT" /srv/minio
rm -f /usr/local/bin/minio
echo "Clean complete."
