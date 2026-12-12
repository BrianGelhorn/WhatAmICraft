#!/usr/bin/env bash
# Reconnect after reboot if the host requires an interactive password.
set -euo pipefail
umask 077
host=${1:?user@host}
[[ $host =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]*@[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]]
dir=${XDG_RUNTIME_DIR:?}/whatamicraft07
mkdir -p "$dir"
export SSH_ASKPASS_REQUIRE=never
opts=(-S "$dir/$host" -oStrictHostKeyChecking=yes -oForwardAgent=no -oClearAllForwardings=yes)
if ssh "${opts[@]}" -O check "$host" 2>/dev/null; then
    exit 0
fi
ssh "${opts[@]}" -oControlMaster=yes -oControlPersist=10m -oServerAliveInterval=30 \
    -oServerAliveCountMax=3 -fNT "$host"
ssh "${opts[@]}" -O check "$host"
