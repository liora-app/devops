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
  # Validate the edge config before anything restarts. A broken Caddyfile fails the deploy here
  # while the running caddy keeps its old config in memory; the bad file is already checked out,
  # so revert the commit and deploy again before caddy restarts for any reason.
  docker compose run --rm --no-deps -T caddy caddy validate --config /etc/caddy/Caddyfile
  docker compose up -d --build --remove-orphans
  # compose does not recreate caddy for a Caddyfile change and caddy does not watch the file:
  # reload in place. A caddy crash-looping on an earlier bad file sits in Docker's restart
  # backoff (up to a minute): restart it now that the file is valid. A caddy that `up` just
  # (re)created may not serve its admin API yet, hence the retries.
  if [ -z "$(docker compose ps --status running -q caddy)" ]; then
    docker compose restart caddy
  fi
  attempt=0
  until docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 10 ]; then
      echo "deploy: caddy reload failed after $attempt attempts" >&2
      exit 1
    fi
    sleep 2
  done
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
