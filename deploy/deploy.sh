#!/usr/bin/env bash
# Install or update erfreelancers.com on the server. Run as root from a clone of this repository:
#   bash deploy/deploy.sh
# The first run creates /docker/erfreelancers/backend.env with a new admin password. Later runs keep the
# settings and the database. If the new version is not healthy, the previous one is started again.
set -euo pipefail
home=/docker/erfreelancers
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
stop() { echo "STOPPED: $*" >&2; exit 1; }
up() { docker compose -f "$root/compose.yml" up -d --no-build --force-recreate; }
healthy() {
  for _ in $(seq 40); do
    docker exec erfreelancers-app python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8018/api/health', timeout=3)" 2>/dev/null && return 0
    sleep 1
  done
  return 1
}
[ "$(id -u)" = 0 ] || stop "run as root"
[ -f "$root/site/index.html" ] || stop "the built pages in site/ are missing"
docker network inspect edge >/dev/null 2>&1 || stop "the shared network 'edge' does not exist"
mkdir -p "$home"
if [ ! -f "$home/backend.env" ]; then
  (umask 077; printf 'ADMIN_PASSWORD=%s\nNOTIFY_TO=\nSMTP_HOST=smtp.gmail.com\nSMTP_PORT=465\nSMTP_USER=\nSMTP_PASSWORD=\n' "$(openssl rand -hex 12)" > "$home/backend.env")
fi
chmod 600 "$home/backend.env"
old=$(docker image inspect -f '{{.Id}}' erfreelancers-app 2>/dev/null || true)
[ -z "$old" ] || docker tag erfreelancers-app erfreelancers-app:previous
docker build -q -t erfreelancers-app "$root" >/dev/null
up
if ! healthy; then
  docker logs --tail 30 erfreelancers-app
  [ -n "$old" ] || stop "the site did not start"
  docker tag erfreelancers-app:previous erfreelancers-app
  up
  healthy || stop "the new version failed and so did the previous one"
  stop "the new version did not start, so the previous one is running again"
fi
echo "erfreelancers-app is running and healthy. The admin password is in $home/backend.env"
