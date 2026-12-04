#!/usr/bin/env bash
set -euo pipefail

export APP_KIND="${APP_KIND:-Franchise}"
export PERSIST_DIR="${PERSIST_DIR:-/data}"
export TZ="${TZ:-Asia/Kolkata}"
export HF_HOME="${HF_HOME:-/models/huggingface}"
export HUGGINGFACE_HUB_CACHE="${HUGGINGFACE_HUB_CACHE:-/models/huggingface/hub}"
export INGEST_KEY="${INGEST_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(12))')}"

mkdir -p "$PERSIST_DIR" "$HF_HOME" "$HUGGINGFACE_HUB_CACHE"

if [[ "${SYNC_ADMIN_ACCOUNT:-1}" == "1" ]]; then
  echo "Synchronizing the configured Admin account..."
  python /app/sync_admin.py
fi

exec uvicorn server:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 1 \
  --proxy-headers
