#!/usr/bin/env bash
# Deploy a verified main commit to the WhatAmICraft mini PC checkout.
# Runs on the self-hosted mini PC runner; never touches runtime data, secrets,
# OpenClaw automations, or the Lenovo render checkout.
set -euo pipefail

: "${GITHUB_WORKSPACE:?GitHub Actions workspace is required}"
: "${DEPLOY_SHA:?Verified main commit is required}"

app_dir="${WHATAMICRAFT_APP_DIR:-$HOME/WhatAmICraft}"
data_dir="${WHATAMICRAFT_DATA_DIR:-$HOME/.local/share/whatamicraft}"
state_dir="$data_dir/deploy-state"
release_marker="$state_dir/release-version"

export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"

fail() {
  echo "Deploy failed: $*" >&2
  exit 1
}

[ -d "$app_dir/.git" ] || fail "Production checkout is missing: $app_dir"
[ "$(cd "$app_dir" && pwd -P)" != "$(cd "$GITHUB_WORKSPACE" && pwd -P)" ] \
  || fail "Runner workspace must not be the production checkout"
command -v git >/dev/null || fail "git is required"
command -v curl >/dev/null || fail "curl is required"
command -v systemctl >/dev/null || fail "systemctl is required"

if [ -n "$(git -C "$app_dir" status --porcelain)" ]; then
  git -C "$app_dir" status --short >&2 || true
  fail "Production checkout has local changes; reconcile them before deploying"
fi

previous_release="$(git -C "$app_dir" rev-parse HEAD)"
git -C "$app_dir" fetch --quiet origin main
git -C "$app_dir" cat-file -e "${DEPLOY_SHA}^{commit}" \
  || fail "Commit $DEPLOY_SHA is not available after fetching main"

write_units() {
  local unit_dir="$HOME/.config/systemd/user"
  install -d -m 700 "$unit_dir"
  install -d -m 700 "$HOME/.local/bin"
  if [ -f "$app_dir/deploy/minipc-watchdog.sh" ]; then
    install -m 0755 "$app_dir/deploy/minipc-watchdog.sh" "$HOME/.local/bin/whatamicraft-watchdog.sh"
  fi
  local svc
  for svc in whatamicraft-studio.service whatamicraft-telegram.service whatamicraft-watchdog.service; do
    [ -f "$app_dir/deploy/$svc" ] || continue
    sed "s|%h/WhatAmICraft|$app_dir|g" "$app_dir/deploy/$svc" > "$unit_dir/$svc"
    chmod 0644 "$unit_dir/$svc"
  done
  systemctl --user daemon-reload
  systemctl --user enable whatamicraft-watchdog.service >/dev/null 2>&1 || true
}

restart_studio() {
  systemctl --user restart whatamicraft-studio.service
  local attempt
  for attempt in $(seq 1 30); do
    if systemctl --user is-active --quiet whatamicraft-studio.service \
      && curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8767/hello >/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

restart_telegram() {
  systemctl --user restart whatamicraft-telegram.service
  local attempt
  for attempt in $(seq 1 30); do
    if systemctl --user is-active --quiet whatamicraft-telegram.service; then
      return 0
    fi
    sleep 2
  done
  return 1
}

rollback() {
  local reason="$1"
  echo "Deploy failed: $reason" >&2
  echo "Rolling back code to $previous_release" >&2
  git -C "$app_dir" checkout --detach --quiet "$previous_release" || true
  write_units >/dev/null 2>&1 || true
  restart_studio >/dev/null 2>&1 || true
  restart_telegram >/dev/null 2>&1 || true
  exit 1
}

if ! git -C "$app_dir" checkout --detach --quiet "$DEPLOY_SHA"; then
  rollback "could not check out $DEPLOY_SHA"
fi

if ! bash "$app_dir/deploy/runtime.sh" /usr/bin/python3 -c "import cairo, numpy" >/dev/null 2>&1; then
  rollback "private runtime is missing cairo/numpy; run deploy/deps.sh manually"
fi

if ! write_units; then
  rollback "could not install user service units"
fi

if ! restart_studio; then
  rollback "Studio did not become healthy at http://127.0.0.1:8767/hello"
fi

if ! restart_telegram; then
  rollback "Telegram bot did not become active"
fi

install -d -m 700 "$state_dir"
printf '%s\n' "$DEPLOY_SHA" > "$release_marker"
echo "Production deployed: $DEPLOY_SHA"
