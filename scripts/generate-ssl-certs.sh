#!/bin/sh
# Generate self-signed SSL certificate for development.
# For production, use Let's Encrypt certbot instead.
# Usage: ./scripts/generate-ssl-certs.sh [DOMAIN]

set -e

DOMAIN="${1:-localhost}"
CERT_DIR="nginx/ssl"
CERT_FILE="${CERT_DIR}/cert.pem"
KEY_FILE="${CERT_DIR}/key.pem"

if [ -f "${CERT_FILE}" ] && [ -f "${KEY_FILE}" ]; then
    echo "SSL certificates already exist at ${CERT_DIR}/"
    echo "Remove them first to regenerate: rm ${CERT_FILE} ${KEY_FILE}"
    exit 0
fi

mkdir -p "${CERT_DIR}"

openssl req -x509 -newkey rsa:4096 -sha256 -days 365 -nodes \
    -keyout "${KEY_FILE}" \
    -out "${CERT_FILE}" \
    -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=AI Cost Control/CN=${DOMAIN}" \
    -addext "subjectAltName=DNS:${DOMAIN},DNS:*.${DOMAIN},IP:127.0.0.1"

chmod 600 "${KEY_FILE}"
chmod 644 "${CERT_FILE}"

echo "Self-signed SSL certificates generated:"
echo "  Certificate: ${CERT_FILE}"
echo "  Private key: ${KEY_FILE}"
echo ""
echo "  Note: Browsers will show a warning for self-signed certs."
echo "  For production, use Let's Encrypt: certbot --nginx -d your-domain.com"
