# Pizza Delivery — API autotests

Автотесты REST API приложения [NZRV-88/TestProject](https://github.com/NZRV-88/TestProject).
Проверяются реальные HTTP-запросы к запущенному приложению с PostgreSQL;
моки и изменения исходного приложения не используются.

Стек: Python 3.10+, pytest, requests, JSON Schema, Allure 2.
Версия приложения для воспроизведения:
`a43ef6f79f6fcbb27b6710fd61cfa756ee4ee2d0`.

## Результат проверки

26 ноября 2026 года: **133 passed, 10 xfailed, 0 failed** из 143 сценариев.
10 ожидаемых падений воспроизводят **3 дефекта приложения**, описанных в
[KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md). В Allure они отображаются как Skipped
с причиной XFAIL. Это не 143 успешно пройденных проверки.

![Allure Overview](docs/allure-overview.png)

![Allure Suites](docs/allure-suites.png)

Скриншоты сделаны с настоящего отчёта после запуска тестов. Исходные результаты
и HTML-отчёт сохранены в [allure-reference.zip](docs/allure-reference.zip).
Лог запуска: [test-run.txt](docs/test-run.txt).
Окружение проверки: Linux, Python 3.12, Java 17, PostgreSQL 16.2.
Приложение собрано Maven и запущено как оригинальный JAR; Docker в этом прогоне
не использовался. Ниже приведён штатный вариант запуска в WSL через Compose.

## Покрытие

| Область | Проверки |
|---|---|
| Создание заказа | HTTP 201, Location, UUID, начальный статус, сохранение адреса и позиций |
| Стоимость и доставка | SMALL/MEDIUM/LARGE, количество, сумма разных позиций, EUR, CENTER/OUTSKIRTS |
| Просмотр | GET по ID, список, соответствие summary полному заказу, неизвестный и неверный ID |
| Валидация | Отсутствующие/null/пустые поля, пустая корзина, неверный размер, нулевое и отрицательное количество |
| Смена статуса | Все 36 пар статусов, разрешённые переходы, HTTP 409 и неизменность заказа при отказе |
| Отмена | HTTP 204 без тела, сохранение и обрезка причины, повтор запроса, конфликт другой причины |
| Полное удаление | HTTP 204, последующий GET 404, исчезновение из списка, повторный DELETE 404 |
| Причина | Пустая/отсутствующая/пробельная причина, границы 1/1000/1001 символов, кириллица |
| Workflow | Полный цикл команд, события и policy, read model, флаги этапов, 400/404 для ID |
| Контракт | Content-Type, обязательные JSON-поля, типы, enum, форматы UUID и даты, структура ошибки |
| Известные дефекты | Неверное тело, null status, запрещённый порядок workflow; правильные ожидания 400/409 |

Проверка валидации сравнивает список до и после запроса. Запуск рассчитан на
отдельный локальный стенд без параллельных писателей и без `pytest-xdist`.
Нагрузочные проверки, UI, безопасность и конкурентные изменения не входят в покрытие.

## Структура проекта

```text
api/client.py             HTTP-клиент и методы API, вложения запросов/ответов в Allure
config/settings.py        BASE_URL и тайм-аут из окружения
data/orders.py            фабрики данных, матрица переходов и ожидаемые значения
schemas/responses.py      JSON Schema ответов и ошибок
tests/conftest.py         фикстуры, создание и очистка собственных заказов
tests/checks.py           общие проверки кодов и JSON-контракта
tests/test_orders.py      создание, чтение, цены, зоны, валидация
tests/test_statuses.py    матрица переходов статусов
tests/test_delete.py      отмена и полное удаление
tests/test_workflow.py    команды и read model демонстрационного workflow
tests/test_known_issues.py регрессии найденных дефектов
scripts/                 запуск и остановка локального приложения
docs/                    дефекты, результаты запуска и скриншоты Allure
```

## 1. Подготовка WSL

Команды выполняются в **Ubuntu под WSL 2**. Исходники лучше хранить в домашней
папке Linux, например `~/projects`, а не на `/mnt/c`.

Для приложения нужен Docker Desktop на Windows: включите WSL 2 engine и
интеграцию с используемым дистрибутивом в Settings → Resources → WSL Integration.
Проверьте, что Docker Desktop запущен. [Документация Docker для WSL](https://docs.docker.com/desktop/features/wsl/).

```bash
sudo apt update
sudo apt install -y git curl unzip python3 python3-venv python3-pip openjdk-17-jre-headless nodejs npm

docker version
docker compose version
python3 --version
java -version
node --version
npm --version
```

Python нужен версии 3.10 или новее. Java используется для генерации Allure;
приложение внутри Docker собирается собственным JDK 17.

## 2. Запуск приложения

Из корня этого проекта:

```bash
bash scripts/start_app.sh
```

Скрипт клонирует исходное приложение в соседний каталог `../TestProject`,
фиксирует указанный commit и запускает `db` и `app` из оригинального Compose.
Порты 5432 и 8080 должны быть свободны. UI для API-тестов не требуется.
При существующем изменённом клоне скрипт останавливается, не перезаписывая файлы.
Чтобы выбрать другое место клонирования:

```bash
APP_DIR="$HOME/projects/pizza-app-under-test" bash scripts/start_app.sh
```

Адрес API: <http://localhost:8080>; Swagger: <http://localhost:8080/swagger-ui/index.html>.

Оригинальная инструкция полного запуска (включая UI):

```bash
cd ../TestProject
docker compose -p pizza-api-autotests up -d --build
cd ../pizza-api-tests
```

Это альтернатива скрипту, а не второй отдельный стенд. Для полного запуска
дополнительно нужен свободный порт 5173.

## 3. Установка и запуск автотестов

Из корня проекта с тестами:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

pytest
```

Все 143 случая, включая 10 известных дефектов, выполняются по умолчанию.
Результаты Allure автоматически записываются в `allure-results/`.
Перед каждым запуском каталог результатов очищается (`--clean-alluredir`),
поэтому результаты разных прогонов не смешиваются.

Другой адрес или тайм-аут:

```bash
BASE_URL=http://localhost:8080 API_TIMEOUT=15 pytest
```

`.env.example` служит образцом; файл `.env` автоматически не подхватывается.

Запуск одной группы:

```bash
pytest tests/test_orders.py
pytest tests/test_statuses.py
```

Проверка известных дефектов без учёта `xfail` — ожидаются реальные падения:

```bash
pytest -m known_bug --runxfail
```

Этот запуск заменит предыдущие Allure results. Для полного отчёта снова выполните
обычный `pytest`. В тестах используются `xfail(strict=True)`: если дефект исправят,
XPASS приведёт к ненулевому коду выхода и укажет на необходимость убрать маркировку.

## 4. Генерация и просмотр Allure

```bash
npm ci
npm run report
npm run report:open
```

В браузере Windows откройте <http://localhost:5252>.
Остановить сервер отчёта — `Ctrl+C`. Не открывайте `allure-report/index.html`
через `file://`: отчёту нужен HTTP-сервер.

В отчёте доступны группы тестов, шаги, HTTP-запросы и ответы, параметры случаев,
окружение и причины ожидаемых падений. Playwright для запуска API-тестов
и просмотра Allure устанавливать не требуется.

Для просмотра приложенного эталонного отчёта без нового запуска:

```bash
unzip docs/allure-reference.zip -d /tmp/pizza-allure-reference
python3 -m http.server 5252 --bind 0.0.0.0 --directory /tmp/pizza-allure-reference/allure-report
```

## 5. Остановка и особенности данных

```bash
bash scripts/stop_app.sh
```

При нестандартном `APP_DIR` передайте его и при остановке.
Скрипт сохраняет Docker volume базы данных.

Каждый тест создаёт собственные заказы. Фикстура пытается удалить только эти
заказы через API, используя сохранённую причину отмены. Доставленные заказы,
заказы у курьера и заказы, отменённые PATCH без причины, удалить по правилам
API нельзя — они остаются на тестовом стенде. Тесты не удаляют чужие данные
и не обращаются напрямую к БД. Повторный прогон не зависит от этих остатков.

## Возможные проблемы запуска

- `docker: command not found` или недоступен daemon: проверьте Docker Desktop
  и WSL Integration, затем перезапустите терминал WSL.
- `port is already allocated`: освободите 5432/8080 либо используйте уже запущенный
  совместимый стенд и задайте `BASE_URL`.
- Приложение не готово: смотрите `docker compose -p pizza-api-autotests
  -f ../TestProject/docker-compose.yml logs app db`.
- `API unavailable`: сначала запустите приложение; API-тесты сами его не запускают.
- Другие результаты на новой версии приложения: воспроизведите на зафиксированном
  commit, затем проверьте изменения контракта и актуальность списка дефектов.
