#!/usr/bin/env bash
# Add the erfreelancers.com block to the shared Caddy file, then check that every other site still answers the same.
# Run as root once erfreelancers-app is healthy. On any problem the previous file is put back.
#   bash deploy/add_to_caddy.sh [CADDYFILE] [CADDY_CONTAINER]
set -euo pipefail
file=${1:-/docker/farmerfoods/deploy/edge/Caddyfile}
caddy=${2:-edge-caddy-1}
home=/docker/erfreelancers
snippet=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/Caddyfile.snippet
stop() { echo "STOPPED: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || stop "run as root"
[ -f "$file" ] || stop "$file does not exist"
if grep -q 'erfreelancers\.com' "$file"; then echo "Already in $file, nothing changed."; exit 0; fi
docker exec "$caddy" wget -q -O /dev/null http://erfreelancers-app:8018/api/health || stop "Caddy cannot reach a healthy erfreelancers-app"

hosts=$(grep -oE '^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}' "$file" | sort -u)
statuses() { for h in $hosts; do echo "$h $(curl -s --noproxy '*' -m 15 -o /dev/null -w '%{http_code}' --resolve "$h:443:127.0.0.1" "https://$h/" || true)"; done; }
before=$(statuses)
backup=$home/Caddyfile.$(date +%Y%m%d-%H%M%S)
cp "$file" "$backup"
# The file is bind-mounted, so it is written in place: replacing it would leave Caddy reading the old one.
restore() { cat "$backup" > "$file"; docker exec "$caddy" caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || true; stop "$1. The previous file is back in place."; }
cat "$snippet" >> "$file"
docker exec "$caddy" caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 || restore "the new configuration is not valid"
docker exec "$caddy" caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || restore "Caddy did not accept the new configuration"
sleep 3
after=$(statuses)
[ "$before" = "$after" ] || { diff <(echo "$before") <(echo "$after") || true; restore "another site answered differently"; }
echo "$after"
echo "erfreelancers.com added. The other sites answer as before. Backup: $backup"
