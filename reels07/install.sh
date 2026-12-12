#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
base=$HOME/.local/opt/whatamicraft07
units=$HOME/.config/systemd/user
role=${1:?noblex or desktop}
case "$role" in
  deps)
    if ! /usr/bin/python3 -c 'import numpy, cairo' || ! command -v ffmpeg >/dev/null ||
       ! command -v ffprobe >/dev/null || ! fc-match -f '%{family}' Lato | grep -qi lato; then
      sudo apt-get update
      sudo apt-get install --no-install-recommends python3-cairo python3-numpy ffmpeg fonts-lato fontconfig
    fi
    /usr/bin/python3 -c 'import numpy, cairo'
    ffmpeg -hide_banner -encoders 2>/dev/null | grep ' libx264 ' >/dev/null
    fc-match -f '%{family}' Lato | grep -i lato
    systemctl --user show-environment >/dev/null
    exit ;;
  activate)
    # Staged code must pass the catalog checks before switching releases.
    [[ "$PWD" == "$base"/release.* ]]
    /usr/bin/python3 engine/generate.py --list >/dev/null
    ln -s "$PWD" "$PWD/link"
    mv -Tf "$PWD/link" "$base/current"
    exit ;;
  noblex)
    task=local
    timeout=110min
    limits=$'CPUQuota=85%\nMemoryHigh=640M\nMemoryMax=900M'
    if [[ $(loginctl show-user "$USER" -p Linger --value) != yes ]]; then
      loginctl enable-linger "$USER" || sudo loginctl enable-linger "$USER"
    fi
    [[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] ;;
  desktop)
    [[ ${2:-} =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*@[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]]
    task="desktop $2"
    timeout=18min
    limits="Environment=WAC_SOCKET=%t/whatamicraft07/$2" ;;
  *) exit 2 ;;
esac
unit="whatamicraft07-$role"
mkdir -p "$units"
cat > "$units/$unit.service" <<EOF
[Unit]
Description=WhatAmICraft 07 $role

[Service]
Type=oneshot
Nice=12
UMask=0077
TimeoutStartSec=$timeout
$limits
ExecStart=/usr/bin/python3 %h/.local/opt/whatamicraft07/current/control.py $task
EOF
cat > "$units/$unit.timer" <<EOF
[Unit]
Description=Check WhatAmICraft 07 inventory ($role)

[Timer]
OnActiveSec=10s
OnUnitInactiveSec=2min
AccuracySec=5s
Unit=$unit.service

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now "$unit.timer"
systemctl --user is-active "$unit.timer"
