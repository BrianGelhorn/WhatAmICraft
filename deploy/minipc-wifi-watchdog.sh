#!/usr/bin/env bash
# Root-level WiFi/DHCP/Tailscale self-healing watchdog for the mini PC.
# Reconnects wlan0 without rebooting, with progressive recovery attempts.
set -u

WIFI_IFACE="${WIFI_IFACE:-wlan0}"
CHECK_INTERVAL="${CHECK_INTERVAL:-15}"
FAILS_BEFORE_RECOVERY="${FAILS_BEFORE_RECOVERY:-2}"
PING_TARGETS="${PING_TARGETS:-1.1.1.1 8.8.8.8}"
HTTPS_TARGETS="${HTTPS_TARGETS:-https://api.telegram.org https://www.cloudflare.com/cdn-cgi/trace}"

log() {
  local msg="$*"
  logger -t wifi-watchdog -- "$msg" 2>/dev/null || true
  printf '%s %s\n' "$(date -Is)" "$msg"
}

link_has_ip() {
  ip -4 addr show dev "$WIFI_IFACE" 2>/dev/null | grep -q 'inet '
}

has_gateway() {
  local gw
  gw="$(ip -4 route show default dev "$WIFI_IFACE" 2>/dev/null | awk 'NR==1 {print $3}')"
  [ -n "$gw" ] && ping -I "$WIFI_IFACE" -c 1 -W 3 "$gw" >/dev/null 2>&1
}

has_internet() {
  local target
  link_has_ip || return 1
  has_gateway || return 1

  local ip_ok=0
  for target in $PING_TARGETS; do
    if ping -I "$WIFI_IFACE" -c 1 -W 3 "$target" >/dev/null 2>&1; then
      ip_ok=1
      break
    fi
  done
  [ "$ip_ok" -eq 1 ] || return 1

  for target in $HTTPS_TARGETS; do
    if curl -fsS -m 6 -o /dev/null "$target" >/dev/null 2>&1; then
      return 0
    fi
  done

  # Some routers block ICMP; fall back to DNS+HTTPS only.
  getent hosts api.telegram.org >/dev/null 2>&1 || return 1
  curl -fsS -m 6 -o /dev/null https://api.telegram.org >/dev/null 2>&1
}

wait_for_internet() {
  local tries="$1"
  local i
  for i in $(seq 1 "$tries"); do
    sleep 3
    if has_internet; then
      return 0
    fi
  done
  return 1
}

reset_tailscale_if_needed() {
  local state
  state="$(tailscale status --json 2>/dev/null | python3 -c \
    'import json,sys; print(json.load(sys.stdin).get("BackendState",""))' 2>/dev/null || true)"
  if [ -n "$state" ] && [ "$state" != "Running" ] && [ "$state" != "Starting" ]; then
    log "Tailscale en estado '${state}'; reintentando."
    timeout 15 tailscale up --timeout=10s >/dev/null 2>&1 || true
  fi
}

recover_wifi() {
  local attempt
  log "Chequeo de internet falló. Iniciando recuperación de ${WIFI_IFACE}..."

  for attempt in 1 2 3; do
    log "Intento ${attempt}/3: reciclando interfaz ${WIFI_IFACE}."
    if command -v rfkill >/dev/null 2>&1; then
      rfkill unblock wifi >/dev/null 2>&1 || true
    fi
    if command -v ifdown >/dev/null 2>&1; then
      ifdown --force "$WIFI_IFACE" >/dev/null 2>&1 || true
    fi
    ip link set "$WIFI_IFACE" down >/dev/null 2>&1 || true
    sleep 2
    ip link set "$WIFI_IFACE" up >/dev/null 2>&1 || true
    if command -v ifup >/dev/null 2>&1; then
      ifup "$WIFI_IFACE" >/dev/null 2>&1 || true
    fi

    if wait_for_internet 8; then
      log "Internet recuperado en intento ${attempt} sin reiniciar."
      reset_tailscale_if_needed
      return 0
    fi

    if [ "$attempt" -eq 2 ]; then
      log "Limpiando procesos colgados de wpa_supplicant/dhcpcd y reiniciando networking.service."
      pkill -f "wpa_supplicant.*${WIFI_IFACE}" >/dev/null 2>&1 || true
      pkill -f "dhcpcd.*${WIFI_IFACE}" >/dev/null 2>&1 || true
      sleep 2
      systemctl restart networking.service >/dev/null 2>&1 || true
      if wait_for_internet 10; then
        log "Internet recuperado tras reiniciar networking.service."
        reset_tailscale_if_needed
        return 0
      fi
    fi
  done

  log "Recuperación agotada por ahora; el watchdog seguirá reintentando."
  return 1
}

log "Iniciado. iface=${WIFI_IFACE} interval=${CHECK_INTERVAL}s"
fails=0

while true; do
  if has_internet; then
    if [ "$fails" -gt 0 ]; then
      log "Internet estable de nuevo tras ${fails} chequeo(s) fallido(s)."
    fi
    fails=0
    reset_tailscale_if_needed
  else
    fails=$((fails + 1))
    log "Chequeo de internet fallido ${fails}/${FAILS_BEFORE_RECOVERY}."
    if [ "$fails" -ge "$FAILS_BEFORE_RECOVERY" ]; then
      recover_wifi || true
      fails=0
    fi
  fi
  sleep "$CHECK_INTERVAL"
done
