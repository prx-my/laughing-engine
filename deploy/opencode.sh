#!/usr/bin/env bash
# Run an opencode command against the app's own opencode server, for example:
#   deploy/opencode.sh auth login     (log in to a model provider, e.g. OpenCode Go)
#   deploy/opencode.sh auth list
cd "$(dirname "$0")/.." && exec docker compose -f deploy/compose.yaml exec app bash -c \
  'set -a; . /app/.env; set +a; OPENCODE_SERVER_PASSWORD=$OPENCODE_PASSWORD exec opencode "$@" --server http://127.0.0.1:4097' _ "$@"
