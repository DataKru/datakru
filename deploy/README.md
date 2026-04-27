# Marquez Deployment

This directory contains scripts and templates to deploy Marquez (API + Web UI) reliably.

## Local/dev usage

From `dataengineeringapp/`:

```bash
docker compose up -d
# API: http://localhost:5000
# UI:  http://localhost:3000
```

Compose uses `config.yml` for explicit DB settings and adds healthchecks and restarts.

## Server deployment

1) Run the setup script on the server (Ubuntu):

```bash
scp -r dataengineeringapp root@SERVER:/opt/app
ssh root@SERVER \
  'bash -lc "cd /opt/app/dataengineeringapp/deploy && bash marquez-setup.sh"'
```

- Creates `/opt/marquez/config.yml` and `/opt/marquez/docker-compose.yml`
- Starts Postgres, Marquez API, and Web UI
- Installs a `systemd` unit `marquez.service`
If you prefer to install the systemd unit manually from the repo template:

```bash
ssh root@SERVER 'cp /opt/app/dataengineeringapp/deploy/systemd/marquez.service /etc/systemd/system/marquez.service && systemctl daemon-reload && systemctl enable marquez && systemctl restart marquez && systemctl status marquez --no-pager'
```


2) Verify:

```bash
ssh root@SERVER 'docker ps'
ssh root@SERVER 'curl -sf http://localhost:5000/api/v1/namespaces | head -c 200; echo'
ssh root@SERVER 'curl -sf http://localhost:3000 | head -c 200; echo'
```

## App environment variables for Marquez links

If DataKru app runs outside Kubernetes (systemd/docker), set:

```bash
MARQUEZ_UI_URL=https://marquez.datakru.com
MARQUEZ_API_URL=https://api.marquez.datakru.com
```

Dev values:

```bash
MARQUEZ_UI_URL=https://marquez.dev.datakru.com
MARQUEZ_API_URL=https://api.marquez.dev.datakru.com
```

These variables control the "Original Marquez UI" button and backend Marquez API calls from the app.

## Nginx HTTPS reverse proxy (recommended)

Proxy Marquez UI at your domain and close high ports externally.

```bash
ssh root@SERVER 'bash -lc "cd /opt/app/dataengineeringapp/deploy && bash setup-nginx.sh YOUR_DOMAIN you@example.com"'
```

- Installs Nginx and Certbot
- Deploys config from `deploy/nginx/marquez.conf.template` (proxies to `127.0.0.1:3000`)
- Issues a Let’s Encrypt cert, sets HTTP->HTTPS redirect

Then lock down UFW to only 80/443 (if desired):

```bash
ssh root@SERVER 'ufw delete allow 3000 || true; ufw delete allow 5000 || true'
```

## Restore/redeploy

If Marquez is unhealthy:

```bash
ssh root@SERVER 'cd /opt/marquez && docker compose pull && docker compose up -d'
ssh root@SERVER 'docker logs marquez-api --tail 200 | cat'
ssh root@SERVER 'docker logs marquez-web --tail 200 | cat'
```

If you need to reset the API/Web containers only:

```bash
ssh root@SERVER 'cd /opt/marquez && docker rm -f marquez-api marquez-web || true && docker compose up -d'
```

Data persists in the `marquez-db-data` volume.
