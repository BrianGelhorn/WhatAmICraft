#!/usr/bin/env bash
# Run on the desktop. Only transfers the v07 engine, controller and optional batch.
set -euo pipefail
umask 077
host=${1:?bash deploy.sh user@host [batch-directory]}
batch=
if [[ $# == 2 ]]; then
    batch=$(realpath "$2")
    compgen -G "$batch/WhatAmICraft-*.json" >/dev/null || { echo 'Lote vacío' >&2; exit 2; }
fi
if [[ -n ${WAC_SEED:-} ]]; then
    WAC_SEED=$(realpath -e "$WAC_SEED")
fi
cd "$(dirname "$0")"
bash connect.sh "$host"
export WAC_SOCKET="$XDG_RUNTIME_DIR/whatamicraft07/$host"
remote=(ssh -S "$WAC_SOCKET" -oBatchMode=yes -oStrictHostKeyChecking=yes -oForwardAgent=no -oClearAllForwardings=yes)
base=.local/opt/whatamicraft07
stage='umask 077; set -eu; base=.local/opt/whatamicraft07; mkdir -p "$base"; dir=$(mktemp -d "$base/release.XXXXXXXX"); tar -xf - -C "$dir"; echo "$dir"'
bundle() {
    tar -cf - control.py engine/*.py engine/*.json install.sh connect.sh deploy.sh runtime.sh deps.sh social.py social_api.py eleven_config.py eleven.html studio.html panel.sh
}
bash install.sh deps
remote_dir=$(bundle | "${remote[@]}" -T "$host" "$stage")
[[ $remote_dir =~ ^\.local/opt/whatamicraft07/release\.[a-zA-Z0-9]+$ ]]
"${remote[@]}" -t "$host" "bash $remote_dir/install.sh deps"
local_dir=$(bundle | (cd "$HOME"; bash -c "$stage"))
bash "$HOME/$local_dir/install.sh" activate
"${remote[@]}" -T "$host" "bash $remote_dir/install.sh activate"
if [[ -n "$batch" ]]; then
    /usr/bin/python3 control.py import "$host" "$batch"
fi
if [[ -n ${WAC_SEED:-} ]]; then
    "${remote[@]}" -T "$host" "bash $base/current/install.sh noblex seed" < "$WAC_SEED"
else
    "${remote[@]}" -T "$host" "bash $base/current/install.sh noblex" < /dev/null
fi
bash "$HOME/$base/current/install.sh" desktop "$host"
"${remote[@]}" -T "$host" "/usr/bin/python3 $base/current/control.py status"
if ! ssh -S none -oBatchMode=yes -oStrictHostKeyChecking=yes -oConnectTimeout=5 \
        -oForwardAgent=no -oClearAllForwardings=yes "$host" true 2>/dev/null; then
    echo "Al perder la conexión, reconectá desde el escritorio con bash ~/$base/current/connect.sh $host"
fi

bash panel.sh "$host"
