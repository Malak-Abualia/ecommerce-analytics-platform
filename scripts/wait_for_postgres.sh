#!/usr/bin/env bash
# Blocks until Postgres accepts connections. Used by container entrypoints /
# CI steps that need the DB ready before running migrations, dbt, or tests.
set -euo pipefail

HOST="${POSTGRES_HOST:-localhost}"
PORT="${POSTGRES_PORT:-5432}"
USER="${POSTGRES_USER:-ecommerce_app}"
TIMEOUT="${WAIT_TIMEOUT:-60}"

echo "Waiting for Postgres at ${HOST}:${PORT} (timeout ${TIMEOUT}s)..."
elapsed=0
until pg_isready -h "$HOST" -p "$PORT" -U "$USER" >/dev/null 2>&1; do
  sleep 2
  elapsed=$((elapsed + 2))
  if [ "$elapsed" -ge "$TIMEOUT" ]; then
    echo "Timed out waiting for Postgres after ${TIMEOUT}s" >&2
    exit 1
  fi
done
echo "Postgres is ready."
