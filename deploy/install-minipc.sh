#!/usr/bin/env bash
# Install/update WhatAmICraft 24/7 user services on the mini PC (no sudo required).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"
mkdir -p "$UNIT_DIR"

# Ensure native Python/Cairo/NumPy runtime exists (no sudo needed)
if ! bash "$REPO_DIR/deploy/runtime.sh" python3 -c "import cairo, numpy" >/dev/null 2>&1; then
    echo "Installing private runtime into ~/.local/opt/whatamicraft ..."
    bash "$REPO_DIR/deploy/deps.sh"
fi

# Verify runtime dependencies
bash "$REPO_DIR/deploy/runtime.sh" python3 -c "import cairo, numpy; print('Runtime OK: cairo + numpy')"
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null && echo "FFmpeg OK"

# Install self-healing watchdog script and user units
install -d -m 700 "$HOME/.local/bin"
install -m 0755 "$REPO_DIR/deploy/minipc-watchdog.sh" "$HOME/.local/bin/whatamicraft-watchdog.sh"
for svc in whatamicraft-studio.service whatamicraft-telegram.service whatamicraft-watchdog.service; do
    sed "s|%h/WhatAmICraft|$REPO_DIR|g" "$REPO_DIR/deploy/$svc" > "$UNIT_DIR/$svc"
done

systemctl --user daemon-reload
systemctl --user enable --now whatamicraft-watchdog.service
systemctl --user enable --now whatamicraft-studio.service whatamicraft-telegram.service
systemctl --user restart whatamicraft-studio.service whatamicraft-telegram.service
systemctl --user restart whatamicraft-watchdog.service
sleep 1.5
systemctl --user is-active whatamicraft-studio.service whatamicraft-telegram.service whatamicraft-watchdog.service
echo "WhatAmICraft services active!"
if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    echo "Para el watchdog de WiFi (root), ejecutá una vez: sudo bash $REPO_DIR/deploy/install-minipc-root-watchdog.sh"
fi
