#!/bin/bash
# FamilyChat Server Setup Script
# Run as root on Ubuntu 22.04 VPS
set -e

echo "=== FamilyChat VPS Setup ==="

# Update system
apt-get update && apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com | sh
usermod -aG docker $USER

# Install Docker Compose
apt-get install -y docker-compose-plugin

# Install other tools
apt-get install -y git curl wget ufw htop fail2ban

# Firewall
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# Fail2ban
systemctl enable fail2ban
systemctl start fail2ban

echo "=== Docker and security setup complete ==="
echo "Please log out and back in for docker group to take effect"
