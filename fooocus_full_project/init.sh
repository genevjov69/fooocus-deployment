#!/usr/bin/env bash
set -euo pipefail

# Load config
if [ -f "./config.env" ]; then
  # shellcheck disable=SC2046
  export $(grep -v '^#' ./config.env | xargs)
fi

# Defaults
ROOT="${ROOT:-$(pwd)/fooocus-proj}"
ALLOW_IP="${ALLOW_IP:-77.70.105.139}"
DASH_PORT="${DASH_PORT:-5000}"
FOO_PORT="${FOO_PORT:-7865}"
NGINX_LISTEN="${NGINX_LISTEN:-8080}"
MINIO_API_PORT="${MINIO_API_PORT:-9000}"
MINIO_CONSOLE_PORT="${MINIO_CONSOLE_PORT:-9090}"
MINIO_ACCESS_KEY="${MINIO_ACCESS_KEY:-admin}"
MINIO_SECRET_KEY="${MINIO_SECRET_KEY:-supersecret123}"
MINIO_BUCKET_DEFAULT="${MINIO_BUCKET_DEFAULT:-models}"
DASHBOARD_DIR="${DASHBOARD_DIR:-$(pwd)/dashboard}"
FOOOCUS_REPO="${FOOOCUS_REPO:-https://github.com/lllyasviel/Fooocus.git}"

echo "[*] Project root: $ROOT"
echo "[*] Dashboard dir: $DASHBOARD_DIR"
echo "[*] Nginx listen: ${NGINX_LISTEN} (remember to map your provider public port to it)"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends python3 python3-venv python3-pip supervisor nginx curl ca-certificates git build-essential wget unzip gettext-base

mkdir -p "$ROOT"/{logs,run,tmp}
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  python3 -m venv "$ROOT/.venv"
fi
"$ROOT/.venv/bin/pip" install --upgrade pip wheel setuptools

# Dashboard deps
if [ -f "$DASHBOARD_DIR/requirements.txt" ]; then
  "$ROOT/.venv/bin/pip" install -r "$DASHBOARD_DIR/requirements.txt"
fi

# Fooocus clone if missing
if [ ! -f "$ROOT/Fooocus/launch.py" ]; then
  echo "[*] Cloning Fooocus..."
  git clone "$FOOOCUS_REPO" "$ROOT/Fooocus"
else
  echo "[*] Fooocus already present."
fi

# MinIO binary
if [ ! -x /usr/local/bin/minio ]; then
  curl -fsSL https://dl.min.io/server/minio/release/linux-amd64/minio -o /usr/local/bin/minio
  chmod +x /usr/local/bin/minio
fi
mkdir -p /srv/minio/data

# Render templates
render() { envsubst < "$1" > "$2"; echo "rendered: $2"; }
TEMPLATES_DIR="$(pwd)/deploy/templates"
render "$TEMPLATES_DIR/supervisor.dashboard.conf.tmpl" "/etc/supervisor/conf.d/dashboard.conf"
render "$TEMPLATES_DIR/supervisor.fooocus.conf.tmpl"   "/etc/supervisor/conf.d/fooocus.conf"
render "$TEMPLATES_DIR/supervisor.minio.conf.tmpl"     "/etc/supervisor/conf.d/minio.conf"
render "$TEMPLATES_DIR/nginx.conf.tmpl"                "/etc/nginx/nginx.conf"

# Start/restart
supervisorctl reread || true
supervisorctl update || true
supervisorctl restart nginx || supervisorctl start nginx || true
supervisorctl restart minio || supervisorctl start minio || true
supervisorctl restart dashboard || supervisorctl start dashboard || true
supervisorctl restart fooocus || supervisorctl start fooocus || true

echo -n "MinIO health: "
curl -sf "http://127.0.0.1:${MINIO_API_PORT}/minio/health/ready" && echo "ready" || echo "not ready"

echo "Open via public port mapped to ${NGINX_LISTEN}: / (Fooocus), /dashboard/ (Dashboard)"
