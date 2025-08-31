# Fooocus Full Project (Dashboard + MinIO + Nginx + Supervisor)

This repo contains:
- `dashboard/` — Flask dashboard with file manager, MinIO integration, service status/actions, logs, large file uploads with progress.
- `deploy/templates/` — templates for supervisor and nginx rendered via `envsubst`.
- `init.sh` — thin installer/runner. Reads `config.env`, installs packages, sets up venv, renders templates, starts services.
- `scripts/` — helper scripts (clean, render).

## Quick start
```bash
git clone <this-repo> && cd <this-repo>
nano config.env   # adjust ports, ROOT, ALLOW_IP etc.
sudo bash init.sh
```

Open:
- Fooocus:   http://<public-ip>:<provider-mapped-to-NGINX_LISTEN>/
- Dashboard: http://<public-ip>:<provider-mapped-to-NGINX_LISTEN>/dashboard/

> Nginx allows only ALLOW_IP.
