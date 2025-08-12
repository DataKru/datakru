#!/usr/bin/env bash
set -euo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"

if [[ -z "${DOMAIN}" ]]; then
  echo "Usage: $0 <domain> [email-for-certbot]"
  exit 1
fi

TEMPLATE_DIR="$(cd "$(dirname "$0")" && pwd)/nginx"
CONF_DST="/etc/nginx/sites-available/marquez.conf"

apt update -y
DEBIAN_FRONTEND=noninteractive apt install -y nginx curl || true

# Install certbot via snap if not present
if ! command -v certbot >/dev/null 2>&1; then
  snap install core || true
  snap refresh core || true
  snap install --classic certbot || true
  ln -sf /snap/bin/certbot /usr/bin/certbot || true
fi

mkdir -p /etc/nginx/sites-available /etc/nginx/sites-enabled
cp -f "${TEMPLATE_DIR}/marquez.conf.template" "${CONF_DST}"
sed -i "s/SERVER_NAME/${DOMAIN}/g" "${CONF_DST}"
ln -sf "${CONF_DST}" /etc/nginx/sites-enabled/marquez.conf

ufw allow 80/tcp || true
ufw allow 443/tcp || true

nginx -t
systemctl enable nginx
systemctl restart nginx

# Obtain TLS certificate and enable HTTPS redirect
if [[ -n "${EMAIL}" ]]; then
  certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos -m "${EMAIL}" --redirect || true
else
  certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos -m "admin@${DOMAIN}" --redirect || true
fi

nginx -t && systemctl reload nginx

echo "Nginx reverse proxy for Marquez is active at https://${DOMAIN}"
