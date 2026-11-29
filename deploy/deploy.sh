#!/usr/bin/env bash
# Pull main and rebuild, then wait until the API answers. GitHub Actions runs this over SSH
# after CI passes on main (the key can run nothing else); you can also run it by hand on the VPS.
# Everything is inside main() so bash reads the whole file before git replaces it.
set -euo pipefail

main() {
  cd "$(dirname "$0")/.."
  git fetch --quiet origin main
  git reset --quiet --hard origin/main
  echo "deploying $(git log --oneline -1)"
  local compose=(docker compose --env-file .env -f deploy/compose.yaml)
  "${compose[@]}" up -d --build --remove-orphans
  docker image prune -f >/dev/null
  for _ in $(seq 1 60); do
    if "${compose[@]}" exec -T app curl -sf localhost:8000/health >/dev/null 2>&1; then
      echo "deployed and healthy"
      return 0
    fi
    sleep 2
  done
  echo "the app did not come up healthy; logs:" >&2
  "${compose[@]}" logs app --tail 40 >&2
  return 1
}

main "$@"
