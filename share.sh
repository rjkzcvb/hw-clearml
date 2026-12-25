#!/usr/bin/env bash
# Открывает ClearML и Streamlit наружу через Cloudflare Quick Tunnel (без регистрации).
#   bash share.sh        включить и показать ссылки
#   bash share.sh stop   закрыть доступ
# Ссылки живут, пока Mac включён и не спит; при перезапуске туннеля адреса меняются.
set -euo pipefail
cd "$(dirname "$0")"
dc() { docker compose --project-directory docker "$@"; }
if [ "${1:-}" = stop ]; then
  dc --profile share rm -sf tunnel-clearml tunnel-demo gateway
  echo "Доступ снаружи закрыт"; exit 0
fi
[ -s docker/state/serving_id ] || { echo "Сначала запусти: bash run_lab.sh"; exit 1; }
dc --profile share up -d --no-deps gateway tunnel-clearml tunnel-demo
link() {
  for _ in $(seq 1 30); do
    u=$(dc logs --no-log-prefix "$1" 2>&1 | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | grep -v '//api\.' | tail -1 || true)
    [ -n "$u" ] && { echo "$u"; return; }
    sleep 2
  done
  echo "не получена (docker compose logs $1)"
}
echo "ClearML:   $(link tunnel-clearml)   teacher / $(sed -n 's/^TEACHER_PASSWORD=//p' docker/.env)"
echo "Streamlit: $(link tunnel-demo)"
echo
echo "Чтобы Mac не уснул: caffeinate -s   (на зарядке, крышка открыта)"
echo "Закрыть доступ:     bash share.sh stop"
