#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../backend"

if [ -z "${TRIPMOTION_ACCESS_TOKEN:-}" ]; then
  TRIPMOTION_ACCESS_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
  export TRIPMOTION_ACCESS_TOKEN
fi

echo "============================================================"
echo " TripMotion AI — Personal Media Server (Zero-Cost Mode)"
echo "============================================================"
echo " Studio Access Key: ${TRIPMOTION_ACCESS_TOKEN}"
echo " Keep this key private; enter it when opening from Android."
echo "============================================================"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

uvicorn app.main:app --host 0.0.0.0 --port 8000 &
UVICORN_PID=$!
trap 'kill $UVICORN_PID 2>/dev/null || true' EXIT

if command -v cloudflared >/dev/null 2>&1; then
  echo "Starting Cloudflare Quick Tunnel..."
  cloudflared tunnel --url http://localhost:8000
else
  echo "cloudflared not found. Install it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
  echo "Backend is running locally on http://localhost:8000"
  wait $UVICORN_PID
fi
