#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
app_dir="${APP_DIR:-${project_dir}/../TestProject}"
# Без -v: данные выделенного стенда сохраняются.
docker compose -p pizza-api-autotests -f "$app_dir/docker-compose.yml" down
