# QuickPizza: нагрузочное тестирование REST API с k6

Проект реализует smoke, авторизацию, корреляцию данных, пять ступеней capacity-test,
SLO, сбор Docker CPU/RAM и автоматический инженерный отчёт.
Нагрузка направляется только на локальный `http://localhost:3333`.

Финальный статус и измерения приведены в [REPORT.md](REPORT.md). Полный прогон
с квотой 0,5 CPU / 512 MiB сохраняет этот отчёт и [HTML-дашборд k6](capacity_report.html).
Отдельный проверочный прогон API описан в [verification/README.md](verification/README.md).

## Быстрый старт в Windows

Запустите Docker Desktop в режиме Linux containers. Потребуются Python 3.10+
и k6 v2.4.0 в `PATH`. Откройте PowerShell в папке проекта:

```powershell
docker version
k6 version
python scripts/run_all.py
```

Если k6 ещё не установлен, скачайте архив `k6-v2.4.0-windows-amd64.zip` из
[релиза k6](https://github.com/grafana/k6/releases/tag/v2.4.0), проверьте его
SHA-256 по файлу `k6-v2.4.0-checksums.txt` из того же релиза и добавьте папку
с распакованным `k6.exe` в `PATH`.

## Быстрый старт в WSL

1. Установите Docker Desktop в Windows, включите WSL 2 engine и интеграцию
   с Ubuntu в Settings → Resources → WSL Integration. Запустите Docker Desktop.
2. Откройте Ubuntu WSL и перейдите в папку проекта. Для этого расположения
   путь из WSL — `/mnt/c/Users/maksi/project/QA/homework6`.
3. Выполните:

```bash
sudo apt update
sudo apt install -y python3 curl ca-certificates unzip
bash scripts/install_k6_wsl.sh
export PATH="$HOME/.local/bin:$PATH"

docker version
k6 version
python3 scripts/run_all.py
```

Установщик k6 закреплён на проверенной версии **v2.4.0**, проверяет SHA-256 и
устанавливает бинарник в `~/.local/bin`. Нужна WSL x86_64; Python 3.10+.
Скрипты Python не требуют pip-зависимостей. Для нового терминала снова задайте
PATH или добавьте ту же строку `export` в `~/.bashrc`.

## Что делает автоматический запуск

1. Проверяет наличие Docker и k6, свободное имя контейнера.
2. Поднимает **новый** QuickPizza на `127.0.0.1:3333` с `--cpus 0.5`,
   `--memory 512m`, `--memory-swap 512m` (без swap сверх RAM).
3. Подтверждает `NanoCpus`, `Memory` и `MemorySwap` через Docker inspect и ждёт API.
4. Запускает `smoke.js` флагами `--vus 5 --duration 15s`. Если checks не 100%,
   capacity не запускается.
5. Параллельно с capacity собирает настоящий поток `docker stats` и CPU/RSS
   процесса генератора k6. Все исходные данные сохраняются.
6. Генерирует встроенный HTML-dashboard k6 и `REPORT.md` с таблицей по ступеням.
7. Если все ступени проходят SLO и подачу, повторяет опыт на свежем контейнере,
   удваивая RATES; максимум три попытки.
8. Сохраняет логи/inspect, затем удаляет только созданный этим запуском контейнер.

Порт 3333 должен быть свободен. Если уже существует контейнер `quickpizza`,
скрипт не останавливает его. Выберите `--container quickpizza-k6` либо освободите
порт самостоятельно. Изменять лимит CPU для основного задания не нужно.

**Образ:** текущий официальный README QuickPizza использует
`ghcr.io/grafana/quickpizza-local:latest`. Старое имя `grafana/quickpizza`
из задания вернуло DENIED при проверке. Для воспроизводимости закреплён
проверенный Linux amd64 manifest:

```text
ghcr.io/grafana/quickpizza-local@sha256:9d6df3cbb94ea61ee79083fdcc047a77d7131d1142d5bd4c9fe943fbd57b588c
```

Приложение использует SQLite по умолчанию в памяти. При каждой попытке контейнер
создаётся заново; накопление данных между попытками не переносится.
Если нужен другой совместимый образ, его можно передать `--image IMAGE`.
Реальное имя/digest и команда записываются в отчёт.

## Структура

```text
smoke.js                 один GET, без блока options
capacity_test.js         setup, scenarios, SLO, два связанных запроса записи
lib/config.js            локальный URL, RATES, временные окна
lib/client.js            HTTP, проверки и метрики
lib/data.js              параметризация и валидация ответов
scripts/run_all.py       запуск ограниченного стенда и опыта
scripts/monitor.py       docker stats и метрики процесса генератора
scripts/analyze.py       объединение RED/USE по времени и создание REPORT.md
scripts/install_k6_wsl.sh установка k6 в WSL с проверкой SHA-256
tests/                   тесты логики параметров и анализатора
verification/            результаты проверки настоящего API без Docker
capacity_report.html     статус до запуска; после запуска — HTML k6
REPORT.md                статус до запуска; после запуска — инженерный отчёт
```

## Профиль и корреляция

Три сценария `ramping-arrival-rate` стартуют одновременно:

| Scenario | Доля итераций | Запросы в итерации |
|---|---:|---|
| quotes | 60% | GET /api/quotes |
| ratings | 20% | GET /api/ratings |
| pizza_rating | 20% | POST /api/pizza → POST /api/ratings |

При успешном потоке каждая общая итерация создаёт в среднем 1,2 HTTP-запроса.
Доли запросов: 50% quotes, по 16,67% чтения ratings, генерации pizza и записи
rating. Таким образом, **чтение : запись = 2 : 1**.

- `setup()` регистрирует уникального пользователя и выполняет логин.
- Полученный токен возвращается всем VU; заголовок — `Authorization: Token ...`.
- `maxCaloriesPerSlice` случайно меняется от 400 до 1200 включительно;
  `mustBeVegetarian` — true/false; max toppings — 2–6, min — 2.
- `pizza.id` берётся из фактического ответа генерации и передаётся в rating.
  `stars` — случайное целое 1–5. Ответ записи проверяется на совпадение ID и stars.
- При ошибке генерации зависимый запрос с вымышленным ID не отправляется.
  Пропуски отражаются в `rating_write_skipped` и снижают фактическую подачу.
- Каждый запрос проверяет ожидаемый статус и валидность тела.
- setup_data с токеном исключается из сохраняемой JSON-сводки.

В arrival-rate сценариях нет `sleep`: темп задаёт executor, а не скорость
завершения предыдущей итерации. В smoke есть пауза 1 с между итерациями.

## Ступени, SLO и подсчёт

По умолчанию пять бизнес-ступеней по **25 секунд**:

| № | Суммарные итерации/с | Ожидаемые HTTP RPS |
|---:|---:|---:|
| 1 | 10 | 12 |
| 2 | 40 | 48 |
| 3 | 160 | 192 |
| 4 | 640 | 768 |
| 5 | 2560 | 3072 |

Для каждой ступени executor выполняет 1-секундный переход, затем держит target
24 секунды. В options технически десять ramp-сегментов, образующих **пять**
25-секундных ступеней. Первые 5 секунд каждой ступени исключаются из сводной
таблицы как переход/стабилизация; в HTML виден весь прогон.

Целевые thresholds:

- `http_req_duration`: `p(95)<150`, `p(99)<300` мс;
- `http_req_failed`: `rate<0.01`;
- `checks`: `rate>0.99`.

Те же условия отдельно применяются к стабильному окну каждой ступени через
теги/custom metrics. Дополнительно контролируется `dropped_iterations==0`.
Статистика endpoint p95/p99 сохраняется для диагностики.

Ступень признаётся подтверждённой только при соблюдении SLO, наличии данных
и фактической подаче не ниже 95% target. Последний критерий не добавлен в SLO
задания: он защищает от ложного вывода «сервер выдержал», когда генератор
не смог подать нагрузку. Отчёт приводит наибольший наблюдавшийся RPS в окне,
выполнившем оба критерия. При недоподаче на других ступенях вывод относится
к подтверждённому окну, а сами ступени с недоподачей остаются неподтверждёнными.

Actual RPS — число завершённых запросов в стабильном окне / 20 с.
Распределение задержек группируется по тому же моменту завершения, затем
соединяется с Docker stats по UTC epoch. Переходные окна и graceful tail
исключаются из таблицы, но остаются в глобальных метриках и HTML.

Один общий пользователь накапливает историю оценок в ходе опыта:
GET ratings постепенно становится дороже. Это часть выбранного профиля,
её нужно учитывать при интерпретации узкого места.

## Результаты и интерпретация

После запуска для сдачи нужны корневые `smoke.js`, `capacity_test.js`,
`capacity_report.html` и `REPORT.md`, а также локальные модули `lib/`.
Для воспроизведения лучше сдавать весь проект вместе со scripts и README.

Исходные доказательства находятся в `results/<UTC>/attempt-NN/`:

- `smoke-summary.json`, `smoke.log`;
- `summary.json`, `k6.log`, оригинальный `capacity_report.html`;
- `docker-stats.jsonl`, `generator.jsonl`;
- `metadata.json`, `docker-inspect.json`, `container.log`;
- `analysis.json`, копия `REPORT.md`.

**k6 exit 99 ожидаем при поиске предела:** это нарушение thresholds.
Оркестратор всё равно сохраняет отчёты. Иные ошибки k6 прерывают запуск.
Глобальный SLO может провалиться при наличии успешных первых ступеней:
это не отменяет постадийный анализ.

Docker CPU 100% означает одно ядро. Поэтому при квоте 0,5 CPU насыщение
ожидается около 50%, а не около 100%. В отчёте CPU и RAM приведены avg/max.
CPU генератора тоже может превышать 100%, используя несколько ядер.

`docker stats` показывает utilization. Для строгого доказательства CPU throttling
нужны cgroup-счётчики; для SQLite locks — SQL/профили. Анализатор не выдаёт
гипотезу о блокировках БД за доказанный факт. Если USE-данных нет, отчёт
помечается неполным. Если все ступени прошли после последней попытки,
указывается нижняя граница и необходимость расширить профиль, а не выдуманный максимум.

## Ручной запуск

Для ручного опыта поднимите свой контейнер с теми же лимитами и параллельно
запустите `docker stats quickpizza`. Из папки проекта:

```bash
mkdir -p results/manual
k6 run --vus 5 --duration 15s smoke.js

SUMMARY_PATH=results/manual/summary.json \
K6_WEB_DASHBOARD=true K6_WEB_DASHBOARD_PORT=-1 \
K6_WEB_DASHBOARD_PERIOD=1s K6_WEB_DASHBOARD_EXPORT=capacity_report.html \
k6 run capacity_test.js
```

Этот ручной способ сам по себе не заполняет Docker jsonl и инженерный отчёт;
полный автоматический сбор выполняет `scripts/run_all.py`.

Для другой лестницы:

```bash
python3 scripts/run_all.py --rates 5,20,80,320,1280 --max-attempts 1
```

## Проверки кода

Node.js нужен только для этих unit-тестов, не для выполнения k6:

```bash
node --test tests/data.test.js
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Настоящий проверочный smoke: 75 запросов, 150/150 checks. Настоящий полный
поток на укороченной лестнице также проверен; это не измерение ограниченного
Docker-стенда. Подробности и данные — `verification/README.md`.

## Необязательное задание A: 1 CPU

Один CPU проверяется отдельным прогоном:

```bash
python3 scripts/run_all.py --cpus 1.0
```

Результаты записываются в `REPORT_1CPU.md` и `capacity_report_1CPU.html`.
Сравните последнюю подтверждённую ступень и фактические RPS с основным прогоном.
Разница в 2 раза не гарантирована: влияют SQLite, размер истории, другие
ресурсы и генератор. Сохраняйте одинаковые правила профиля/окон и образ.
Необязательный Prometheus/Grafana-стенд не включён в базовую работу.

## Источники

- [QuickPizza README](https://github.com/grafana/quickpizza#run-locally-with-docker)
- [QuickPizza OpenAPI](https://github.com/grafana/quickpizza/blob/main/quickpizza-openapi.yaml)
- [k6 web dashboard и HTML export](https://grafana.com/docs/k6/latest/results-output/web-dashboard/)
- [ramping-arrival-rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/ramping-arrival-rate/)
- [Установка k6](https://grafana.com/docs/k6/latest/set-up/install-k6/)
