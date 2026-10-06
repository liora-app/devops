#!/bin/sh
# Runs ON THE SERVER from the devops checkout, after .github/workflows/deploy.yml
# has reset the target service's checkout to the commit being deployed.
#   deploy.sh server | web-client   → rebuild and restart that compose service
#   deploy.sh devops                → rebuild and restart the whole stack
# Host layout (docs/runbooks/deploy.md): <root>/devops, <root>/server, <root>/web-client.
set -eu

service="${1:-devops}"
case "$service" in
  server | web-client | devops) ;;
  *) echo "deploy: unknown service: $service" >&2; exit 1 ;;
esac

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

target_dir="../$service"
echo "deploy: $service @ $(git -C "$target_dir" rev-parse --short HEAD) — $(git -C "$target_dir" log -1 --format=%s)"

if [ "$service" = devops ]; then
  docker compose up -d --build --remove-orphans
else
  docker compose up -d --build "$service"
fi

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
# Build cache grows with every on-host build (30 GB disk): drop entries unused for a week.
docker builder prune -f --filter until=168h
