#!/usr/bin/env bash
# One-time preparation of a fresh Ubuntu 24.04 EC2 server. Run it ON the server as the normal login user (ubuntu):
#   bash ec2-setup.sh
# It installs Docker from Ubuntu's own packages, adds a swap file as a safety net, and creates /opt/doc-assistant.
set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then echo "Run this as your normal user (it uses sudo where needed), not as root."; exit 1; fi

sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 curl
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"   # so deploys can run docker without sudo (takes effect on the next login)

# 4 GB of swap: a safety net while the models load, not a substitute for RAM.
if ! grep -q /swapfile /proc/swaps; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

sudo mkdir -p /opt/doc-assistant
sudo chown "$USER":"$USER" /opt/doc-assistant

echo
echo "Done. Next: create /opt/doc-assistant/.env (see deploy/README.md, step 5), then log out and back in once."
