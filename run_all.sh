#!/usr/bin/env bash
# Поднимает ClearML локально и выполняет ДЗ на 4 балла:
# сервер + трекинг экспериментов + несколько версий датасета.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

echo "==> 1/5 Проверяю Docker"
docker info >/dev/null 2>&1 || { echo "Docker не запущен: открой Docker Desktop и повтори"; exit 1; }

echo "==> 2/5 Генерирую ключи API (один раз)"
if [ ! -s docker/.env ]; then
  AK=$(openssl rand -hex 15 | tr 'a-f' 'A-F')
  SK=$(openssl rand -hex 32)
  printf "CLEARML_AGENT_ACCESS_KEY=%s\nCLEARML_AGENT_SECRET_KEY=%s\n" "$AK" "$SK" > docker/.env
fi
source docker/.env

echo "==> 3/5 docker compose up (первый раз качает образы, ~5-10 минут)"
(cd docker && docker compose up -d)
printf "Жду apiserver"
for i in $(seq 1 90); do
  curl -sf http://localhost:8008/debug.ping >/dev/null && break
  printf "."; sleep 5
done
echo
curl -sf http://localhost:8008/debug.ping >/dev/null || { echo "apiserver не поднялся, смотри: cd docker && docker compose logs apiserver"; exit 1; }

cat > clearml.conf <<CONF
api {
  web_server: http://localhost:8080
  api_server: http://localhost:8008
  files_server: http://localhost:8081
  credentials { "access_key" = "$CLEARML_AGENT_ACCESS_KEY", "secret_key" = "$CLEARML_AGENT_SECRET_KEY" }
}
CONF
export CLEARML_CONFIG_FILE="$ROOT/clearml.conf"

echo "==> 4/5 Python venv + зависимости"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q clearml pandas pyarrow scikit-learn joblib

echo "==> 5/5 Датасеты и эксперименты"
if [ ! -f .datasets_done ]; then
  .venv/bin/python src/01_upload_datasets.py && touch .datasets_done
fi
.venv/bin/python src/02_train.py --dataset-version 1.1 --model logreg
.venv/bin/python src/02_train.py --dataset-version 1.3 --model logreg
.venv/bin/python src/02_train.py --dataset-version 1.3 --model bernoulli_nb --max-features 1000

echo
echo "ГОТОВО. Открой http://localhost:8080  (пароль: docker/.env или вывод run_lab.sh)"
echo "  Projects -> Amazon reviews demo -> 3 эксперимента (выдели все -> Compare)"
echo "  Datasets -> Amazon reviews demo dataset -> версии 1.0..1.3"
