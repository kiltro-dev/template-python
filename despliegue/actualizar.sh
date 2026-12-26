#!/usr/bin/env bash
# Despliegue continuo "por tirón" (el repo es público: nada de runners propios).
# Cada 5 minutos un temporizador de systemd corre este script en el servidor:
# si main avanzó y la CI de ese commit pasó en GitHub, actualiza y reconstruye.
# Si el servicio no queda sano, vuelve al commit anterior.
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="kiltro-dev/template-python"
REGISTRO="${HOME}/lucerna-despliegue.log"
COMPOSE=(docker compose -f compose.yaml -f despliegue/compose.servidor.yaml)
anotar() { echo "$(date -u +%FT%TZ) $*" >> "$REGISTRO"; }

exec 9>/tmp/lucerna-actualizar.lock
flock -n 9 || exit 0

git fetch -q origin main
actual=$(git rev-parse HEAD)
nuevo=$(git rev-parse origin/main)
[ "$actual" = "$nuevo" ] && exit 0

estado=$(curl -fsS -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/${REPO}/commits/${nuevo}/check-runs" | python3 -c '
import json, sys
corridas = json.load(sys.stdin).get("check_runs", [])
if not corridas:
    print("sin-ci")
elif any(c["status"] != "completed" for c in corridas):
    print("pendiente")
elif all(c["conclusion"] in ("success", "skipped", "neutral") for c in corridas):
    print("ok")
else:
    print("falla")')

case "$estado" in
  ok) ;;
  pendiente) exit 0 ;;
  *)
    marca="/tmp/lucerna-avisado-${nuevo}"
    [ -f "$marca" ] || { anotar "no despliego ${nuevo:0:7}: CI ${estado}"; touch "$marca"; }
    exit 0 ;;
esac

anotar "desplegando ${nuevo:0:7} (antes ${actual:0:7})"
git merge -q --ff-only origin/main
"${COMPOSE[@]}" up -d --build >> "$REGISTRO" 2>&1

sano() {
  docker exec lucerna-interfaz python -c \
    "import urllib.request; urllib.request.urlopen('http://localhost:8000/salud', timeout=5)" 2>/dev/null
}
for _ in $(seq 1 40); do
  sleep 3
  if sano; then anotar "listo ${nuevo:0:7}"; exit 0; fi
done

anotar "ALERTA: ${nuevo:0:7} no quedó sano; vuelvo a ${actual:0:7}"
git reset -q --hard "$actual"
"${COMPOSE[@]}" up -d --build >> "$REGISTRO" 2>&1
exit 1
