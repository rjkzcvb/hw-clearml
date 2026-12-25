#!/usr/bin/env bash
# Вся лаба одной командой. Повторный запуск безопасен: готовые шаги пропускаются.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE=docker/.env
dc() { docker compose --project-directory docker "$@"; }

echo "==> Проверяю Docker"
docker info >/dev/null 2>&1 || { echo "Docker не запущен: открой Docker Desktop и повтори"; exit 1; }

echo "==> Ключи и пароли (docker/.env, в git не попадает)"
mkdir -p docker/state data
touch "$ENV_FILE"; chmod 600 "$ENV_FILE"
get() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -1; }
put() { grep -v "^$1=" "$ENV_FILE" > "$ENV_FILE.tmp" || true; echo "$1=$2" >> "$ENV_FILE.tmp"; mv "$ENV_FILE.tmp" "$ENV_FILE"; chmod 600 "$ENV_FILE"; }
ensure() { [ -n "$(get "$1")" ] || put "$1" "$(openssl rand -hex "$2")"; }
ensure CLEARML_AGENT_ACCESS_KEY 15; ensure CLEARML_AGENT_SECRET_KEY 32
for n in APISERVER FILESERVER WEBSERVER; do ensure "${n}_KEY" 15; ensure "${n}_SECRET" 32; done
ensure SESSION_SECRET 32; ensure TOKEN_SECRET 32
ensure NIKOLAY_PASSWORD 8; ensure TEACHER_PASSWORD 6
sed "s/__NIKOLAY_PASSWORD__/$(get NIKOLAY_PASSWORD)/; s/__TEACHER_PASSWORD__/$(get TEACHER_PASSWORD)/" docker/apiserver.conf.template > docker/clearml_config/apiserver.conf

echo "==> Собираю образ (первый раз 3-7 минут)"
dc --profile tools build -q tools

echo "==> Запускаю ClearML и агентов"
dc up -d
dc restart apiserver >/dev/null 2>&1   # перечитать список пользователей
printf "    жду сервер"
ok=""
for _ in $(seq 1 90); do
  if curl -sf http://localhost:8008/debug.ping >/dev/null && curl -sf -o /dev/null http://localhost:8080/; then ok=1; break; fi
  printf "."; sleep 4
done
echo
[ -n "$ok" ] || { echo "Сервер не поднялся: cd docker && docker compose logs --tail 50 apiserver webserver"; exit 1; }

dc --profile tools run --rm tools python lab/user_keys.py < /dev/null
set -a; . docker/state/user_keys; set +a

echo "==> Датасет, пайплайн, эксперименты, модель"
dc --profile tools run --rm tools python lab/run.py < /dev/null
put SERVING_ID "$(cat docker/state/serving_id)"

echo "==> Запускаю serving и streamlit"
dc --profile serving up -d
printf "    жду модель"
answer=""
for _ in $(seq 1 60); do
  answer=$(curl -s -m 10 -X POST http://localhost:8082/serve/sentiment -H 'Content-Type: application/json' \
    -d '{"text": "Broke after two days, total waste of money"}' || true)
  case "$answer" in *Negative*) break;; esac
  printf "."; sleep 4
done
echo
case "$answer" in *Negative*) ;; *) echo "Модель не отвечает: $answer"; echo "Логи: cd docker && docker compose logs --tail 50 clearml-serving"; exit 1;; esac

cat <<TXT

ГОТОВО
  ClearML:    http://localhost:8080   nikolay / $(get NIKOLAY_PASSWORD)
              для преподавателя:      teacher / $(get TEACHER_PASSWORD)
  Streamlit:  http://localhost:8501
  API модели: http://localhost:8082/serve/sentiment

Публичные ссылки для преподавателя: bash share.sh
TXT
