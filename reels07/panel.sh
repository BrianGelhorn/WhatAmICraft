#!/usr/bin/env bash
# Reuse the render SSH connection and bind the UI on loopback only.
set -euo pipefail
cd "$(dirname "$0")"
host=${1:?usuario@equipo}
bash connect.sh "$host"
socket="$XDG_RUNTIME_DIR/whatamicraft07/$host"
sshcmd=(ssh -S "$socket" -oBatchMode=yes -oStrictHostKeyChecking=yes -oForwardAgent=no)
base=.local/opt/whatamicraft07/current
key=$("${sshcmd[@]}" -T "$host" "python3 $base/social.py token")
[[ "$key" =~ ^[A-Za-z0-9_-]{40,50}$ ]]
check() {
    printf '%s' "$key" | python3 -c 'import sys,hashlib,urllib.request as r
expected=hashlib.sha256(sys.stdin.buffer.read()).hexdigest()
try:
    with r.build_opener(r.ProxyHandler({})).open("http://127.0.0.1:8767/hello",timeout=2) as res:
        assert res.geturl()=="http://127.0.0.1:8767/hello" and res.read(80).decode()==expected
except Exception:
    sys.exit(1)'
}
if ! check; then
    "${sshcmd[@]}" -O forward -L 127.0.0.1:8767:127.0.0.1:8767 "$host"
fi
for i in {1..15}; do
    if check; then
        echo "Conectado al estudio en 127.0.0.1:8767"
        xdg-open "http://127.0.0.1:8767/#$key" >/dev/null 2>&1 &
        exit 0
    fi
    sleep 1
done
echo 'No se pudo validar el panel. Estado del servicio en la Noblex:' >&2
"${sshcmd[@]}" -T "$host" 'systemctl --user is-active whatamicraft07-social.service; journalctl --user -u whatamicraft07-social.service -n 8 --no-pager'
exit 1
