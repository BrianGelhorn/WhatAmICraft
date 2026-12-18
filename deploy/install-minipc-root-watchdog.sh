#!/usr/bin/env bash
# Install the root-level WiFi watchdog on the mini PC. Requires sudo:
#   sudo bash deploy/install-minipc-root-watchdog.sh
set -euo pipefail

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  echo "Ejecutá con sudo: sudo bash $0" >&2
  exit 1
fi

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

install -m 0755 "$REPO_DIR/deploy/minipc-wifi-watchdog.sh" /usr/local/sbin/wifi-watchdog.sh
install -m 0644 "$REPO_DIR/deploy/wifi-watchdog.service" /etc/systemd/system/wifi-watchdog.service
systemctl daemon-reload
systemctl enable --now wifi-watchdog.service
systemctl restart wifi-watchdog.service
systemctl --no-pager --full status wifi-watchdog.service | head -12
echo "Watchdog WiFi root instalado y activo."
