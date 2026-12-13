#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
base=$HOME/.local/opt/whatamicraft07
units=$HOME/.config/systemd/user
role=${1:?noblex or desktop}
case "$role" in
  deps)
    bash deps.sh
    if ! systemctl --user show-environment >/dev/null; then
      echo "No hay sesión systemd de usuario en $(hostname). Revisá el acceso a systemctl --user." >&2
      exit 1
    fi
    exit ;;
  activate)
    # Staged code must pass the catalog checks before switching releases.
    [[ "$PWD" == "$base"/release.* ]]
    bash runtime.sh /usr/bin/python3 engine/generate.py --list >/dev/null
    ln -s "$PWD" "$PWD/link"
    mv -Tf "$PWD/link" "$base/current"
    exit ;;
  noblex)
    task=local
    timeout=110min
    limits=$'CPUQuota=85%\nMemoryHigh=640M\nMemoryMax=900M'
    if [[ $(loginctl show-user "$USER" -p Linger --value) != yes ]]; then
      loginctl --no-ask-password enable-linger "$USER" || true
    fi
    if [[ $(loginctl show-user "$USER" -p Linger --value) == yes ]]; then
      echo "Noblex: servicio habilitado incluso sin sesión de usuario"
    else
      echo "AVISO: linger desactivado. El control puede detenerse al cerrar la última sesión de $USER." >&2
    fi ;;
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

if [[ "$role" == noblex ]]; then
    cat > "$units/whatamicraft07-social.service" <<EOF
[Unit]
Description=WhatAmICraft 07 publishing and metrics
After=network.target

[Service]
Type=simple
UMask=0077
NoNewPrivileges=yes
Nice=5
Restart=on-failure
RestartSec=20s
TimeoutStopSec=90s
ExecStart=/bin/bash %h/.local/opt/whatamicraft07/current/runtime.sh /usr/bin/python3 %h/.local/opt/whatamicraft07/current/social.py serve

[Install]
WantedBy=default.target
EOF
    systemctl --user daemon-reload
    systemctl --user stop whatamicraft07-social.service
    if [[ ${2:-} == seed ]]; then
        bash "$base/current/runtime.sh" /usr/bin/python3 "$base/current/social.py" seed
    fi
    for old in "$HOME/MinecraftQuizGuesser" "$HOME/WhatAmICraft" "$HOME/whatamicraft"; do
        if [[ -f "$old/data/publishing-secrets.json" || -f "$old/scripts/publish_worker.py" ]]; then
            bash "$base/current/runtime.sh" /usr/bin/python3 "$base/current/social.py" import-config "$old" || echo 'Conectá las cuentas desde el panel.'
            break
        fi
    done
    systemctl --user enable --now whatamicraft07-social.service
    systemctl --user is-active whatamicraft07-social.service
fi
