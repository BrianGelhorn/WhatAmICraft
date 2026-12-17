#!/usr/bin/env bash
# Root-level one-time hardening & low-RAM optimization for the WhatAmICraft 24/7 mini PC (Intel Atom Z3735F / Debian):
#   1. Adds intel_idle.max_cstate=1 to GRUB_CMDLINE_LINUX_DEFAULT (prevents Bay Trail C6/C7 SIGILL/freezes)
#      and updates GRUB.
#   2. Grants user `brian` minimal passwordless sudo ONLY for rebooting via the Telegram bot button,
#      validated with visudo -cf.
#   3. (--optimize) Activates 1 GiB compressed zram swap (priority 100, much faster than eMMC swap),
#      tunes sysctl for zram, caps journald, and disables unused docker/containerd/bluetooth daemons
#      (safe to run live without interrupting OpenClaw or rebooting).
#   4. Optionally triggers a clean reboot when invoked with --reboot.
set -euo pipefail

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    echo "Ejecutá este script con sudo: sudo bash $0 [--optimize] [--reboot]" >&2
    exit 1
fi

DO_REBOOT=0
DO_OPTIMIZE=0
TARGET_USER="${WAC_USER:-brian}"
for arg in "$@"; do
    case "$arg" in
        --reboot) DO_REBOOT=1 ;;
        --optimize) DO_OPTIMIZE=1 ;;
        *) echo "Argumento desconocido: $arg" >&2; exit 2 ;;
    esac
done

echo "=== 1/2 · Configurando intel_idle.max_cstate=1 en /etc/default/grub ==="
GRUB_FILE="/etc/default/grub"
if [[ -f "$GRUB_FILE" ]]; then
    if grep -Eq '^GRUB_CMDLINE_LINUX_DEFAULT=.*intel_idle\.max_cstate=1' "$GRUB_FILE"; then
        echo "OK: intel_idle.max_cstate=1 ya estaba presente en $GRUB_FILE."
    else
        cp -a "$GRUB_FILE" "${GRUB_FILE}.bak.$(date +%Y%m%d%H%M%S)"
        python3 - "$GRUB_FILE" <<'PY'
import re, sys
from pathlib import Path

p = Path(sys.argv[1])
txt = p.read_text(encoding='utf-8')
m = re.search(r'^GRUB_CMDLINE_LINUX_DEFAULT="([^"]*)"', txt, re.M)
if m:
    cur = m.group(1).strip()
    new_val = (cur + ' intel_idle.max_cstate=1').strip()
    txt = txt[:m.start()] + f'GRUB_CMDLINE_LINUX_DEFAULT="{new_val}"' + txt[m.end():]
else:
    txt = txt.rstrip() + '\nGRUB_CMDLINE_LINUX_DEFAULT="quiet intel_idle.max_cstate=1"\n'
p.write_text(txt, encoding='utf-8')
PY
        grep '^GRUB_CMDLINE_LINUX_DEFAULT=' "$GRUB_FILE"
        if command -v update-grub >/dev/null 2>&1; then
            update-grub
        elif command -v grub-mkconfig >/dev/null 2>&1; then
            grub-mkconfig -o /boot/grub/grub.cfg
        else
            echo "AVISO: no se encontró update-grub ni grub-mkconfig." >&2
        fi
    fi
else
    echo "AVISO: no existe $GRUB_FILE; saltando configuración de GRUB." >&2
fi

echo "=== 2/2 · Habilitando permiso mínimo de reinicio para el bot de Telegram ($TARGET_USER) ==="
SUDOERS_TMP="/tmp/whatamicraft-reboot.$$"
SUDOERS_DST="/etc/sudoers.d/whatamicraft-reboot"
cat > "$SUDOERS_TMP" <<EOF
# Allow WhatAmICraft Telegram bot (running as $TARGET_USER) to reboot the mini PC cleanly.
$TARGET_USER ALL=(root) NOPASSWD: /usr/sbin/reboot, /usr/bin/systemctl reboot
EOF
chmod 0440 "$SUDOERS_TMP"
visudo -cf "$SUDOERS_TMP"
mv "$SUDOERS_TMP" "$SUDOERS_DST"
chmod 0440 "$SUDOERS_DST"
echo "OK: $SUDOERS_DST instalado y validado con visudo."

if [[ "$DO_OPTIMIZE" -eq 1 ]]; then
    echo "=== 3/3 · Optimizando RAM/zram y desactivando servicios ociosos (en vivo) ==="
    # 3a. Persistent 1 GiB compressed zram swap (priority 100 > eMMC swap)
    cat > /usr/local/sbin/whatamicraft-zram <<'ZRAM_SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
SIZE_BYTES="${ZRAM_SIZE_BYTES:-1073741824}"
case "${1:-start}" in
  start)
    if grep -q '^/dev/zram0 ' /proc/swaps 2>/dev/null; then
      echo "zram0 ya activo."
      exit 0
    fi
    modprobe zram num_devices=1
    if [[ -e /sys/block/zram0/reset ]]; then
      echo 1 > /sys/block/zram0/reset 2>/dev/null || true
    fi
    if [[ -w /sys/block/zram0/comp_algorithm ]]; then
      for alg in zstd lz4; do
        if grep -qw "$alg" /sys/block/zram0/comp_algorithm 2>/dev/null; then
          echo "$alg" > /sys/block/zram0/comp_algorithm
          break
        fi
      done
    fi
    echo "$SIZE_BYTES" > /sys/block/zram0/disksize
    mkswap -L zram0 /dev/zram0 >/dev/null
    swapon -p 100 /dev/zram0
    echo "zram0 activado (${SIZE_BYTES} bytes, prioridad 100)."
    ;;
  stop)
    swapoff /dev/zram0 2>/dev/null || true
    echo 1 > /sys/block/zram0/reset 2>/dev/null || true
    ;;
esac
ZRAM_SCRIPT
    chmod 0755 /usr/local/sbin/whatamicraft-zram

    cat > /etc/systemd/system/whatamicraft-zram.service <<'ZRAM_UNIT'
[Unit]
Description=WhatAmICraft Compressed zram Swap (1 GiB, prio 100)
After=local-fs.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/whatamicraft-zram start
ExecStop=/usr/local/sbin/whatamicraft-zram stop

[Install]
WantedBy=multi-user.target
ZRAM_UNIT

    systemctl daemon-reload
    systemctl enable --now whatamicraft-zram.service

    # 3b. Kernel memory tuning for zram on 2 GiB RAM + eMMC
    cat > /etc/sysctl.d/99-whatamicraft-memory.conf <<'SYSCTL_EOF'
# Prefer compressed zram over slow eMMC swap; disable swap readahead for zram
vm.swappiness = 100
vm.page-cluster = 0
vm.vfs_cache_pressure = 100
SYSCTL_EOF
    sysctl --system >/dev/null 2>&1 || sysctl -p /etc/sysctl.d/99-whatamicraft-memory.conf

    # 3c. Cap systemd-journald disk & RAM usage
    mkdir -p /etc/systemd/journald.conf.d
    cat > /etc/systemd/journald.conf.d/whatamicraft.conf <<'JOURNAL_EOF'
[Journal]
SystemMaxUse=60M
RuntimeMaxUse=20M
JOURNAL_EOF
    systemctl restart systemd-journald || true

    # 3d. Disable unused heavy daemons (0 docker containers, headless server)
    for unit in docker.service docker.socket containerd.service bluetooth.service; do
        if systemctl list-unit-files "$unit" >/dev/null 2>&1; then
            systemctl disable --now "$unit" 2>/dev/null || true
            echo "Desactivado: $unit"
        fi
    done

    echo "=== Estado actual de memoria y swap ==="
    free -h
    cat /proc/swaps
fi

if [[ "$DO_REBOOT" -eq 1 ]]; then
    echo "Reiniciando la mini PC ahora..."
    sync
    /usr/sbin/reboot
else
    echo "Listo. Reiniciá la mini PC cuando quieras para activar intel_idle.max_cstate=1."
fi
