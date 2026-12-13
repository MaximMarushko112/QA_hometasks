# UI Testing Playground — Web autotests

Проект браузерных автотестов для [UI Testing Playground](http://www.uitestingplayground.com/home).
Реализованы проверки **трёх задач**, семь тестовых случаев.
Стек: Python 3.10+, Playwright, pytest, Allure 2.

Результат контрольного прогона на реальном сайте — **7 из 7 проверок прошли**.
Окружение и время выполнения указаны в [логе](docs/test-run.txt) и
в сохранённом Allure-отчёте.

В качестве примера организации использован
[проект с урока](https://github.com/NZRV-88/web-project-at): отдельные Page Object,
управление жизненным циклом браузера и Allure. Язык и библиотеки выбраны другие,
поскольку условие разрешает любой язык. Cucumber/BDD для этого объёма не требуется.

## Выбранные задачи и проверки

| Задача | Проверки | Случаев |
|---|---|---:|
| [Text Input](http://www.uitestingplayground.com/textinput) | Переименование кнопки: латиница, кириллица, спецсимволы; повторное переименование; пустое имя не заменяет предыдущее | 5 |
| [AJAX Data](http://www.uitestingplayground.com/ajax) | До запроса результата нет; после клика появляется индикатор; после ответа — ожидаемый текст; индикатор скрывается; по результату можно кликнуть | 1 |
| [Dynamic Table](http://www.uitestingplayground.com/dynamictable) | Значение CPU Chrome в таблице совпадает с жёлтой плашкой; проверка повторяется после двух перезагрузок | 1 |

В Dynamic Table текущий индекс CPU каждый раз определяется по заголовку.
Строка Chrome ищется по точному имени процесса. Тест не предполагает постоянный
порядок строк/столбцов и не требует, чтобы случайные значения обязательно менялись.

В Text Input ввод выполняется через `press_sequentially`, а клик по кнопке
переводит фокус из поля и вызывает `change`. Текст не записывается напрямую
через JavaScript. Пустой ввод проверяется по фактическому правилу этой страницы:
кнопка сохраняет последнее непустое имя.

В AJAX Data используется ожидание конкретного элемента с тайм-аутом 60 секунд.
Сайт описывает задержку ответа около 15 секунд. Фиксированные `sleep` и
`wait_for_timeout`, принудительные клики и подмена ответов не используются.

## Паттерны и организация

| Приём | Где реализован | Назначение |
|---|---|---|
| Page Object | `pages/` | Каждая задача представлена классом; селекторы и действия скрыты от тестовых сценариев |
| Simple Factory | `core/browser_factory.py` | Создание Chromium/Firefox/WebKit по конфигурации сосредоточено в одном месте |
| Внедрение зависимостей через pytest fixtures | `tests/conftest.py` | Браузер, конфигурация и страницы передаются тестам; жизненный цикл не дублируется |

Page Object не содержит проверки бизнес-результатов: они находятся в тестах.
Проверки наличия страницы/элемента внутри методов используются как ожидания
готовности. Один браузер используется в пределах сессии, но каждый тест получает
новый BrowserContext: cookies и localStorage не разделяются.

```text
config/settings.py          URL, браузер, режим и тайм-ауты из окружения
core/browser_factory.py    создание браузера
pages/base_page.py         общая навигация
pages/text_input_page.py   действия и локаторы Text Input
pages/ajax_data_page.py    действия и локаторы AJAX Data
pages/dynamic_table_page.py чтение метрики из динамической таблицы
data/button_names.py       данные параметризованных проверок
tests/conftest.py          fixtures, изоляция и сбор диагностики
tests/test_text_input.py   тесты ввода
tests/test_ajax_data.py    тест загрузки AJAX
tests/test_dynamic_table.py тест таблицы
docs/                     скриншоты и сохранённый отчёт
```

## Запуск в WSL

Команды выполняются в **Ubuntu под WSL 2** из папки проекта.
Тесты обращаются к удалённому сайту UI Testing Playground.

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openjdk-17-jre-headless nodejs npm unzip git

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium

pytest
```

Установка системных библиотек браузера может запросить пароль `sudo`.
Python должен быть версии 3.10 или новее. Java нужна только Allure CLI.
Playwright скачивает совместимую версию браузера; отдельно устанавливать Chrome
или Chromedriver не требуется.

По умолчанию Chromium запускается без окна. Для отображения окна нужна поддержка
GUI/WSLg; в таком окружении можно выполнить:

```bash
HEADLESS=false pytest
```

Запуск отдельных задач:

```bash
pytest tests/test_text_input.py
pytest tests/test_ajax_data.py
pytest tests/test_dynamic_table.py
```

## Запуск в Windows

Откройте PowerShell в папке проекта. Понадобится Python 3.10 или новее.
Для генерации Allure также понадобятся Java и Node.js с npm.

```powershell
python -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) '.venv-win\browsers'
.\.venv-win\Scripts\python.exe -m playwright install chromium
.\.venv-win\Scripts\python.exe -m pytest
```

В новой сессии PowerShell задайте `PLAYWRIGHT_BROWSERS_PATH` той же командой
перед запуском тестов.

## Allure

```bash
npm ci
npm run report
npm run report:open
```

В браузере откройте <http://127.0.0.1:5252>. Для остановки сервера
нажмите `Ctrl+C`. Через `file://` HTML-отчёт корректно работать не будет.

При обычном запуске pytest очищает `allure-results/` для нового прогона и
копирует туда историю из последнего сгенерированного `allure-report/`.
Выполняйте `npm run report` после каждого прогона, который хотите видеть в
истории. На первом отчёте график Trend ещё пуст: ему нужны несколько прогонов.
Повторная генерация по тем же результатам точек не добавляет.

Чтобы проверить один файл и сохранить результаты полного прогона, укажите
отдельный каталог, например
`pytest tests/test_text_input.py --alluredir=artifacts/text-input-results`.

В отчёте доступны:

- три группы сценариев с результатами по каждой задаче в Suites и Behaviors;
- названия сценариев, параметры и шаги Page Object;
- скриншот, URL и DOM страницы для каждого теста;
- сообщения консоли и неуспешные сетевые запросы;
- при падении — Playwright trace как ZIP-вложение;
- параметры окружения, сведения о локальном запуске и история прогонов.

На панели Overview общее число тестов — семь. Три группы соответствуют трём
задачам, а распределение проверок внутри них — 5, 1 и 1. При полностью зелёном
прогоне блок Categories остаётся пустым.

Локальные trace-файлы сохраняются также в `artifacts/`. Для просмотра:

```bash
python -m playwright show-trace artifacts/ИМЯ_ТЕСТА.zip
```

Скриншоты контрольного прогона:

![Allure Overview](docs/allure-overview.png)

![Allure Suites](docs/allure-suites.png)

Лог: [test-run.txt](docs/test-run.txt).
Сохранённый HTML-отчёт вместе с исходными результатами:
[allure-reference.zip](docs/allure-reference.zip).

Чтобы посмотреть приложенный отчёт без нового запуска в WSL:

```bash
unzip docs/allure-reference.zip -d /tmp/playground-allure-reference
python3 -m http.server 5252 --bind 127.0.0.1 --directory /tmp/playground-allure-reference/allure-report
```

Тот же архив можно открыть из PowerShell:

```powershell
Expand-Archive docs/allure-reference.zip -DestinationPath artifacts/allure-reference -Force
python -m http.server 5252 --bind 127.0.0.1 --directory artifacts/allure-reference/allure-report
```

## Конфигурация

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `BASE_URL` | `http://www.uitestingplayground.com` | Адрес сайта |
| `BROWSER` | `chromium` | `chromium`, `firefox`, `webkit` |
| `HEADLESS` | `true` | Запуск без окна |
| `ACTION_TIMEOUT_MS` | `15000` | Ожидания действий и обычных проверок |
| `NAVIGATION_TIMEOUT_MS` | `60000` | Ожидание загрузки страницы |
| `AJAX_TIMEOUT_MS` | `60000` | Ожидание результата AJAX |
| `BROWSER_PROXY` | не задана | Прокси браузера, если нужен в сети пользователя |
| `IGNORE_HTTPS_ERRORS` | `false` | Исключение проверки TLS для окружений с собственным прокси |

Пример:

```bash
AJAX_TIMEOUT_MS=90000 pytest tests/test_ajax_data.py
```

`.env.example` содержит образец, но `.env` автоматически не загружается.
Для другого браузера сначала установите его:

```bash
python -m playwright install --with-deps firefox
BROWSER=firefox pytest
```

Контрольный прогон выполняется в Chromium; поддержка выбора других движков
не означает выполненную проверку во всех браузерах.

## Ограничения и диагностика

Это браузерные проверки реального внешнего сайта. Его недоступность, ошибки
CDN или блокировка сторонних скриптов могут привести к падению теста.
Такие падения не переводятся автоматически в skip/xfail и не скрываются ретраями.
Посмотрите URL, Network errors и Browser console в Allure, затем повторите
запуск после устранения сетевой проблемы.

Если Playwright сообщает `Executable doesn't exist`, активируйте `.venv` и
повторите `python -m playwright install --with-deps chromium`.
Если не удаётся запустить браузер с окном в WSL, используйте режим по умолчанию
`HEADLESS=true`.

Официальная документация:
[Page Object](https://playwright.dev/python/docs/pom),
[ожидания/assertions](https://playwright.dev/python/docs/test-assertions),
[установка браузеров](https://playwright.dev/python/docs/browsers),
[Allure Pytest](https://allurereport.org/docs/pytest/).
