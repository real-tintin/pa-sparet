#!/usr/bin/env bash
# Start the game and work out which address the phones should use.
set -euo pipefail
cd "$(dirname "$0")/.."

setting() { # from the environment, otherwise from .env
  local value="${!1:-}"
  if [[ -z "$value" && -f .env ]]; then
    value=$(sed -n "s/^$1=//p" .env | tail -1)
  fi
  printf '%s' "$value"
}

lan_address() {
  if [[ "$(uname)" == Darwin ]]; then
    local card
    card=$(route -n get default 2>/dev/null | awk '/interface:/ {print $2}')
    # With a VPN on, the default route isn't the Wi-Fi.
    ipconfig getifaddr "$card" 2>/dev/null || ipconfig getifaddr en0 || ipconfig getifaddr en1
  else
    ip -4 route get 192.0.2.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p'
  fi
}

PORT=$(setting PORT)
export PORT=${PORT:-8000}
PUBLIC_URL=$(setting PUBLIC_URL)
if [[ -z "$PUBLIC_URL" ]] && address=$(lan_address) && [[ -n "$address" ]]; then
  PUBLIC_URL="http://$address:$PORT"
fi
export PUBLIC_URL

docker compose up --detach --build --wait app

echo
echo "Host:       http://127.0.0.1:$PORT/host"
echo "TV:         http://127.0.0.1:$PORT/tv"
echo "Phones:     ${PUBLIC_URL:-unknown address, enter it in the host view}"
if [[ -n "$(setting HOST_PIN)" ]]; then
  echo "Host code:  the one you set in HOST_PIN"
else
  echo "Host code:  $(docker compose logs --no-log-prefix app | sed -n 's/.*Host code: //p' | tail -1)"
fi
