#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
i=0
until docker compose exec -T web wget -qO- http://127.0.0.1/api/health; do
  i=$((i+1)); [ "$i" -lt 40 ] || exit 1
  sleep 3
done
docker compose exec -T worker celery -A service.tasks:celery_app inspect ping --timeout=8 | grep pong
