#!/usr/bin/env bash
# Runs ON the server (uploaded and started by the Deploy workflow).
#   remote-deploy.sh <api-image> <web-image> <registry-user>      the registry token arrives on stdin
set -euo pipefail

API_IMAGE="$1"; WEB_IMAGE="$2"; REG_USER="$3"
cd /opt/doc-assistant

[ -f .env ] || { echo "ERROR: /opt/doc-assistant/.env is missing. Create it first (see deploy/README.md)."; exit 1; }

# Log in only for this deploy, with a short-lived token; remove the saved login at the end.
trap 'docker logout ghcr.io >/dev/null 2>&1 || true' EXIT
docker login ghcr.io -u "$REG_USER" --password-stdin >/dev/null

# Remember what is running, so a plain `docker compose` later (or a reboot) keeps the same release.
printf 'API_IMAGE=%s\nWEB_IMAGE=%s\n' "$API_IMAGE" "$WEB_IMAGE" > .deploy.env
COMPOSE=(docker compose --env-file .env --env-file .deploy.env)

echo "Pulling $API_IMAGE and $WEB_IMAGE ..."
"${COMPOSE[@]}" pull api web
"${COMPOSE[@]}" up -d --no-build --remove-orphans   # the api creates / updates the tables on start, then the worker and web follow

# Wait until the API answers through the web proxy. The first start downloads the models (several GB): be patient.
port=$(grep -E '^WEB_PORT=' .env | tail -1 | cut -d= -f2- | tr -d ' "' || true)
port="${port:-8080}"
echo "Waiting for http://localhost:${port}/health ..."
for i in $(seq 1 90); do
  if curl -fsS "http://localhost:${port}/health" >/dev/null 2>&1; then
    echo "Healthy after about $((i * 10))s. Running:"
    "${COMPOSE[@]}" ps --format 'table {{.Service}}\t{{.Status}}'
    docker image prune -f >/dev/null   # drop images of earlier releases
    exit 0
  fi
  sleep 10
done

echo "ERROR: not healthy after 15 minutes. Recent logs:"
"${COMPOSE[@]}" logs --tail 40 api worker
exit 1
