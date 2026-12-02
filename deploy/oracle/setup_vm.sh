#!/usr/bin/env bash
# One-time setup of the Oracle Cloud Free Tier VM (Ubuntu 22.04/24.04, ARM Ampere A1).
# Run on the VM:  curl -fsSL <raw url> | bash     or copy it over and run  bash setup_vm.sh
# Installs Docker Engine + the compose plugin, opens port 80 in the OS firewall and prepares ~/cloud-ids.
# Ports 22 and 80 must ALSO be opened in the Oracle Cloud security list (see deploy/oracle/README.md).
set -euo pipefail

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"

# Ubuntu images on Oracle ship restrictive iptables rules that block port 80 even when the
# cloud security list allows it.
if ! sudo iptables -C INPUT -p tcp --dport 80 -j ACCEPT 2>/dev/null; then
  sudo iptables -I INPUT 6 -p tcp --dport 80 -j ACCEPT
  command -v netfilter-persistent >/dev/null 2>&1 || sudo apt-get install -y iptables-persistent
  sudo netfilter-persistent save
fi

mkdir -p ~/cloud-ids/saved_models
docker --version
docker compose version
echo "Done. Log out and back in so the docker group applies, then add the GitHub Secrets."
