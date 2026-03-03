#!/bin/bash
# FamilyChat Deploy Script
set -e

echo "=== Deploying FamilyChat ==="

# Pull latest
git pull origin main

# Build images
docker compose build --no-cache api

# Run migrations
docker compose run --rm api python manage.py migrate --noinput

# Restart services
docker compose up -d --force-recreate api worker nginx

echo "=== Deploy complete ==="
docker compose ps
