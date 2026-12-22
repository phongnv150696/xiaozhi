#!/usr/bin/env bash
# [LEGACY - Ubuntu 24.04 VPS only, NOT for Termux/Android]
# Không chạy file này trên Termux: không có sudo/systemd/ufw/fail2ban mặc định và
# không cần root. Với Termux dùng TERMUX.md + deploy/termux/xiaozhi.sh.
#
# Hardening script for Ubuntu 24.04 VPS before deploying Xiaozhi to the Internet.
# Run as root or with sudo: sudo bash deploy/harden_ubuntu.sh

set -euo pipefail

echo "[1/5] Updating system packages and enabling automatic security updates..."
apt-get update -y
apt-get install -y unattended-upgrades fail2ban ufw
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "[2/5] Hardening SSH (disable password login & root password login)..."
cat << 'EOF' > /etc/ssh/sshd_config.d/99-xiaozhi-hardening.conf
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PermitRootLogin prohibit-password
PubkeyAuthentication yes
MaxAuthTries 3
X11Forwarding no
AllowAgentForwarding no
EOF
systemctl reload ssh || systemctl reload sshd

echo "[3/5] Configuring UFW firewall (default deny incoming)..."
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment 'SSH'
ufw allow 80/tcp comment 'HTTP'
ufw allow 443/tcp comment 'HTTPS'
# Note: Internal services (3000, 3001, 5000, 5002) remain closed to the internet!
ufw --force enable
ufw status verbose

echo "[4/5] Configuring fail2ban for SSH and Nginx..."
cat << 'EOF' > /etc/fail2ban/jail.local
[DEFAULT]
bantime = 1h
findtime = 10m
maxretry = 5

[sshd]
enabled = true
port = ssh
backend = systemd

[nginx-http-auth]
enabled = true

[nginx-botsearch]
enabled = true
EOF
systemctl enable fail2ban
systemctl restart fail2ban

echo "[5/5] Done! Remember:"
echo " - Set strong JWT_SECRET_KEY, ADMIN_INITIAL_PASSWORD, CORS_ALLOWED_ORIGINS in .env"
echo " - Keep API_HOST=127.0.0.1 and AUDIO_HOST=127.0.0.1 behind Nginx"
echo " - If using Docker, bind ports as 127.0.0.1:PORT:PORT so UFW is not bypassed"
