#!/usr/bin/env bash
# User-level self-healing watchdog for the WhatAmICraft 24/7 mini PC.
# Detects hung/crashed user services, network loss and Tailscale disconnects,
# and recovers them without rebooting. Runs as `brian` via systemd --user.
set -u

STATE_DIR="${WAC_DATA:-$HOME/.local/share/whatamicraft}"
HEARTBEAT_FILE="${WAC_TELEGRAM_HEARTBEAT:-$STATE_DIR/telegram-heartbeat.json}"
CHECK_INTERVAL="${WATCHDOG_INTERVAL:-30}"
HEARTBEAT_STALE="${WATCHDOG_HEARTBEAT_STALE:-300}"
STUDIO_URL="${WATCHDOG_STUDIO_URL:-http://127.0.0.1:8767/hello}"
GATEWAY_URL="${WATCHDOG_GATEWAY_URL:-http://127.0.0.1:18789/health}"

GATEWAY_UNIT="openclaw-gateway.service"
STUDIO_UNIT="whatamicraft-studio.service"
TELEGRAM_UNIT="whatamicraft-telegram.service"

log() {
  printf '%s %s\n' "$(date -Is)" "$*"
  logger -t whatamicraft-watchdog -- "$*" 2>/dev/null || true
}

http_ok() {
  curl -fsS -m 6 -o /dev/null "$1" >/dev/null 2>&1
}

internet_ok() {
  # Check HTTPS + DNS (what the bots actually need), across independent targets.
  curl -fsS -m 6 -o /dev/null https://api.telegram.org >/dev/null 2>&1 && return 0
  curl -fsS -m 6 -o /dev/null https://www.cloudflare.com/cdn-cgi/trace >/dev/null 2>&1 && return 0
  curl -fsS -m 6 -o /dev/null https://www.google.com/generate_204 >/dev/null 2>&1 && return 0
  return 1
}

telegram_api_ok() {
  curl -fsS -m 6 -o /dev/null https://api.telegram.org >/dev/null 2>&1
}

unit_active() {
  systemctl --user is-active --quiet "$1" 2>/dev/null
}

unit_age() {
  local ts sec
  ts="$(systemctl --user show -p ActiveEnterTimestamp --value "$1" 2>/dev/null || true)"
  sec="$(date -d "$ts" +%s 2>/dev/null || echo 0)"
  if [ "$sec" -le 0 ]; then
    echo 999999
  else
    echo $(( $(date +%s) - sec ))
  fi
}

recover_unit() {
  local unit="$1" reason="$2"
  log "Reiniciando ${unit}: ${reason}"
  systemctl --user reset-failed "$unit" >/dev/null 2>&1 || true
  systemctl --user restart "$unit" >/dev/null 2>&1 || true
}

tailscale_state() {
  tailscale status --json 2>/dev/null | python3 -c \
    'import json,sys; print(json.load(sys.stdin).get("BackendState",""))' 2>/dev/null || true
}

tailscale_recover() {
  local state="$1"
  log "Tailscale en estado '${state}'; reintentando conexión."
  timeout 15 tailscale up --timeout=10s >/dev/null 2>&1 || true
}

log "Iniciado. interval=${CHECK_INTERVAL}s heartbeat_stale=${HEARTBEAT_STALE}s"

gateway_fails=0
studio_fails=0
telegram_fails=0
net_fails=0
tailscale_fails=0
internet_down=0

while true; do
  now="$(date +%s)"

  if internet_ok; then
    if [ "$internet_down" -eq 1 ]; then
      log "Internet recuperado."
    fi
    internet_down=0
    net_fails=0

    # Tailscale should reconnect itself, but nudge it if it stays stuck.
    ts_state="$(tailscale_state)"
    if [ -n "$ts_state" ] && [ "$ts_state" != "Running" ] && [ "$ts_state" != "Starting" ]; then
      tailscale_fails=$((tailscale_fails + 1))
      if [ "$tailscale_fails" -ge 2 ]; then
        tailscale_recover "$ts_state"
        tailscale_fails=0
      fi
    else
      tailscale_fails=0
    fi

    # --- OpenClaw gateway ---
    if ! unit_active "$GATEWAY_UNIT"; then
      gateway_fails=$((gateway_fails + 1))
      if [ "$gateway_fails" -ge 2 ]; then
        recover_unit "$GATEWAY_UNIT" "servicio inactivo"
        gateway_fails=0
      fi
    elif http_ok "$GATEWAY_URL"; then
      if [ "$gateway_fails" -gt 0 ]; then log "OpenClaw Gateway sano nuevamente."; fi
      gateway_fails=0
    else
      if [ "$(unit_age "$GATEWAY_UNIT")" -gt 120 ]; then
        gateway_fails=$((gateway_fails + 1))
        if [ "$gateway_fails" -ge 3 ]; then
          recover_unit "$GATEWAY_UNIT" "health check falló ${gateway_fails} veces"
          gateway_fails=0
        fi
      else
        gateway_fails=0
      fi
    fi

    # --- WhatAmICraft Studio ---
    if ! unit_active "$STUDIO_UNIT"; then
      studio_fails=$((studio_fails + 1))
      if [ "$studio_fails" -ge 2 ]; then
        recover_unit "$STUDIO_UNIT" "servicio inactivo"
        studio_fails=0
      fi
    elif http_ok "$STUDIO_URL"; then
      if [ "$studio_fails" -gt 0 ]; then log "Studio sano nuevamente."; fi
      studio_fails=0
    else
      if [ "$(unit_age "$STUDIO_UNIT")" -gt 30 ]; then
        studio_fails=$((studio_fails + 1))
        if [ "$studio_fails" -ge 2 ]; then
          recover_unit "$STUDIO_UNIT" "health check falló ${studio_fails} veces"
          studio_fails=0
        fi
      else
        studio_fails=0
      fi
    fi

    # --- Telegram approval bot ---
    if ! unit_active "$TELEGRAM_UNIT"; then
      telegram_fails=$((telegram_fails + 1))
      if [ "$telegram_fails" -ge 2 ]; then
        recover_unit "$TELEGRAM_UNIT" "servicio inactivo"
        telegram_fails=0
      fi
    else
      hb=0
      if [ -f "$HEARTBEAT_FILE" ]; then
        hb="$(stat -c %Y "$HEARTBEAT_FILE" 2>/dev/null || echo 0)"
      fi
      age=$(( now - hb ))
      if [ "$hb" -eq 0 ]; then
        # Older bot build without heartbeat support: only monitor process liveness.
        telegram_fails=0
      elif [ "$age" -le "$HEARTBEAT_STALE" ]; then
        if [ "$telegram_fails" -gt 0 ]; then log "Bot de Telegram sano nuevamente."; fi
        telegram_fails=0
      elif telegram_api_ok && [ "$(unit_age "$TELEGRAM_UNIT")" -gt 180 ] && [ "$age" -gt "$HEARTBEAT_STALE" ]; then
        telegram_fails=$((telegram_fails + 1))
        if [ "$telegram_fails" -ge 2 ]; then
          recover_unit "$TELEGRAM_UNIT" "sin heartbeat desde hace ${age}s"
          telegram_fails=0
        fi
      fi
    fi
  else
    internet_down=1
    net_fails=$((net_fails + 1))
    if [ "$net_fails" -eq 1 ] || [ $((net_fails % 10)) -eq 0 ]; then
      log "Internet caído (${net_fails} chequeos). El watchdog WiFi del sistema intenta reconectar."
    fi
    # Do not churn local services while WAN is down; WiFi recovery is handled
    # by wifi-watchdog (root) and Tailscale reconnects when the link returns.
    gateway_fails=0
    studio_fails=0
    telegram_fails=0
  fi

  sleep "$CHECK_INTERVAL"
done
