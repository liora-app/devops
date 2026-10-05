#!/bin/sh
# Runs ON THE SERVER from the repo checkout, after .github/workflows/deploy.yml
# has reset it to the commit being deployed. Setup: docs/runbooks/deploy.md.
set -eu

cd "$(dirname "$0")/.."

if [ ! -f compose.yaml ]; then
  echo "deploy: no compose.yaml yet (stack not chosen) — nothing to deploy."
  exit 0
fi

# .env is hand-managed on the host and never committed.
if [ ! -f .env ]; then
  echo "deploy: .env is missing in $(pwd) — create it on the host (docs/runbooks/deploy.md)." >&2
  exit 1
fi

echo "deploy: $(git rev-parse --short HEAD) — $(git log -1 --format=%s)"
docker compose up -d --build --remove-orphans

# Optional health check: set HEALTHCHECK_URL=http://127.0.0.1:<port>/<path> in .env.
health_url=$(sed -n 's/^HEALTHCHECK_URL=//p' .env | tail -n 1 | tr -d "\"'\r")
if [ -n "$health_url" ]; then
  attempt=0
  until curl -fsS -o /dev/null "$health_url"; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ]; then
      echo "deploy: health check failed after $attempt attempts: $health_url" >&2
      docker compose ps >&2
      exit 1
    fi
    sleep 2
  done
  echo "deploy: healthy ($health_url)"
fi

# Reclaim space from dangling images only — never `docker system prune -a`,
# which also deletes the images the running stack needs.
docker image prune -f
