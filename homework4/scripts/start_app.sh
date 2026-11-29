#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
app_dir="${APP_DIR:-${project_dir}/../TestProject}"
revision="a43ef6f79f6fcbb27b6710fd61cfa756ee4ee2d0"

command -v docker >/dev/null || { echo 'Docker не найден. Включите интеграцию Docker Desktop с WSL.' >&2; exit 1; }
docker compose version >/dev/null
docker info >/dev/null

if [[ ! -e "$app_dir" ]]; then
  git clone --no-checkout https://github.com/NZRV-88/TestProject.git "$app_dir"
  git -C "$app_dir" checkout --detach "$revision"
elif [[ ! -d "$app_dir/.git" ]]; then
  echo "Путь уже занят и не является клоном Git: $app_dir" >&2
  exit 1
fi

if [[ "$(git -C "$app_dir" rev-parse HEAD)" != "$revision" ]] || [[ -n "$(git -C "$app_dir" status --porcelain)" ]]; then
  echo "Нужен чистый клон на commit $revision. Укажите другой APP_DIR; существующие файлы не изменены." >&2
  exit 1
fi

# UI для API-тестов не требуется. Используется оригинальный Compose приложения.
docker compose -p pizza-api-autotests -f "$app_dir/docker-compose.yml" up -d --build db app

for ((attempt=0; attempt<120; attempt++)); do
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 http://localhost:8080/orders || true)"
  if [[ "$code" == "200" ]]; then
    echo 'API готово: http://localhost:8080; Swagger: http://localhost:8080/swagger-ui/index.html'
    exit 0
  fi
  sleep 1
done
docker compose -p pizza-api-autotests -f "$app_dir/docker-compose.yml" logs --tail=80 app
echo 'API не стало доступно за отведённое время.' >&2
exit 1
