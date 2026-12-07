#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  umask 077
  sed "s/replace_with_random_hex/$(openssl rand -hex 32)/" .env.example > .env
fi
if grep -q replace_with_random_hex .env; then echo "Set a random PostgreSQL password in .env"; exit 1; fi
docker compose config -q
docker compose up -d --build
sh deploy/health.sh
