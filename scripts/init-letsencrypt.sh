#!/bin/sh
# Initialize Let's Encrypt SSL certificate for production.
# Usage: ./scripts/init-letsencrypt.sh your-domain.com your-email@example.com
#
# Prerequisites:
#   1. Domain DNS must point to this server
#   2. Ports 80/443 must be open (firewall)
#   3. docker compose must be running (nginx on port 80)

set -e

DOMAIN="${1:?Usage: $0 <domain> <email>}"
EMAIL="${2:?Usage: $0 <domain> <email>}"
STAGING="${3:-1}"  # Default to staging (dry-run); set to 0 for real cert

STAGING_FLAG=""
if [ "$STAGING" = "1" ]; then
    STAGING_FLAG="--staging"
    echo "[INFO] Using Let's Encrypt staging environment (dry-run)"
fi

CERT_PATH="nginx/ssl"
mkdir -p "$CERT_PATH"

echo "[INFO] Requesting certificate for ${DOMAIN}..."

docker compose run --rm certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    -d "${DOMAIN}" \
    --email "${EMAIL}" \
    --agree-tos \
    --no-eff-email \
    --force-renewal \
    ${STAGING_FLAG}

# Copy certificates to nginx ssl directory
if [ "$STAGING" = "0" ]; then
    CERT_SRC="/etc/letsencrypt/live/${DOMAIN}"
    echo "[INFO] Copying certs to ${CERT_PATH}/"
    cp "${CERT_SRC}/fullchain.pem" "${CERT_PATH}/cert.pem"
    cp "${CERT_SRC}/privkey.pem" "${CERT_PATH}/key.pem"
    chmod 600 "${CERT_PATH}/key.pem"
    chmod 644 "${CERT_PATH}/cert.pem"
    echo "[INFO] Reloading nginx..."
    docker compose exec nginx nginx -s reload
    echo "[OK] Certificate installed. HTTPS should now be active."
else
    echo "[INFO] Staging run complete. Re-run with STAGING=0 for a real certificate."
fi
