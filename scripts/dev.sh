#!/usr/bin/env sh
set -eu

if [ ! -f .env ]; then
  echo 'Missing .env. Copy .env.example to .env and change the local-only password.' >&2
  exit 1
fi

docker compose --env-file .env -f infra/compose.yaml up --build
