#!/bin/bash
# Setup Let's Encrypt SSL
# Usage: ./setup_ssl.sh yourdomain.com admin@yourdomain.com
DOMAIN=${1:-yourdomain.com}
EMAIL=${2:-admin@yourdomain.com}

# First start nginx without SSL for ACME challenge
docker compose up -d nginx

# Get certificate for all subdomains
docker compose run --rm certbot certonly \
  --webroot \
  --webroot-path=/var/www/certbot \
  --email "$EMAIL" \
  --agree-tos \
  --no-eff-email \
  -d "$DOMAIN" \
  -d "api.$DOMAIN" \
  -d "admin.$DOMAIN"

echo "SSL certificate obtained!"
echo "Update nginx/conf.d/default.conf with your domain names, then restart nginx"
docker compose restart nginx
