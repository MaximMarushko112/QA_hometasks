from datetime import datetime
import json
from pathlib import Path
import platform
from shutil import copytree
from uuid import uuid4
import warnings

import allure
import pytest
from playwright.sync_api import Error, expect, sync_playwright

from config.settings import Settings
from core.browser_factory import BrowserFactory
from pages.ajax_data_page import AjaxDataPage
from pages.dynamic_table_page import DynamicTablePage
from pages.text_input_page import TextInputPage


@pytest.fixture(scope="session")
def settings():
    return Settings.from_env()


@pytest.fixture(scope="session")
def browser(settings):
    with sync_playwright() as playwright:
        browser = BrowserFactory.create(playwright, settings)
        yield browser
        browser.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"report_{report.when}", report)


@pytest.fixture
def page(browser, settings, request):
    """Отдельный контекст на каждый тест: cookies/storage не разделяются."""
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        locale="en-US",
        ignore_https_errors=settings.ignore_https_errors,
    )
    context.set_default_timeout(settings.action_timeout_ms)
    context.set_default_navigation_timeout(settings.navigation_timeout_ms)
    expect.set_options(timeout=settings.action_timeout_ms)
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    page = context.new_page()
    console = []
    network_errors = []
    page.on("console", lambda message: console.append(f"{message.type}: {message.text}"))
    page.on("pageerror", lambda error: console.append(f"pageerror: {error}"))
    page.on("requestfailed", lambda r: network_errors.append(f"{r.method} {r.url}: {r.failure}"))
    page.on("response", lambda r: network_errors.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 else None)
    try:
        yield page
    finally:
        try:
            allure.attach(page.url, "Page URL", allure.attachment_type.TEXT)
            allure.attach("\n".join(console) or "No browser console messages",
                          "Browser console", allure.attachment_type.TEXT)
            allure.attach("\n".join(network_errors) or "No failed requests",
                          "Network errors", allure.attachment_type.TEXT)
            for name, attachment_type, capture in (
                ("Состояние страницы", allure.attachment_type.PNG,
                 lambda: page.screenshot(full_page=True, timeout=10000)),
                ("Page DOM", allure.attachment_type.HTML, page.content),
            ):
                try:
                    allure.attach(capture(), name, attachment_type)
                except Error as exc:
                    warnings.warn(f"Не удалось сохранить {name}: {exc}")
            report = getattr(request.node, "report_call", None)
            if report is None or report.failed:
                path = Path("artifacts") / f"{request.node.originalname}-{uuid4().hex}.zip"
                path.parent.mkdir(parents=True, exist_ok=True)
                context.tracing.stop(path=path)
                allure.attach.file(str(path), name="Playwright trace", extension="zip")
            else:
                context.tracing.stop()
        except Error as exc:
            warnings.warn(f"Не удалось сохранить Playwright trace: {exc}")
        finally:
            context.close()


@pytest.fixture
def text_input_page(page, settings):
    return TextInputPage(page, settings)


@pytest.fixture
def ajax_data_page(page, settings):
    return AjaxDataPage(page, settings)


@pytest.fixture
def dynamic_table_page(page, settings):
    return DynamicTablePage(page, settings)


@pytest.fixture(scope="session", autouse=True)
def report_environment(request, settings):
    report_dir = request.config.getoption("allure_report_dir")
    if not report_dir:
        return

    directory = Path(report_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    project_dir = request.config.rootpath
    previous_history = project_dir / "allure-report" / "history"
    build_order = 1
    if directory == project_dir / "allure-results" and previous_history.is_dir():
        copytree(previous_history, directory / "history", dirs_exist_ok=True)
        previous_trend = previous_history / "history-trend.json"
        if previous_trend.is_file():
            builds = json.loads(previous_trend.read_text(encoding="utf-8"))
            build_order += max((build.get("buildOrder") or 0 for build in builds), default=0)

    executor = {
        "name": "Локальный запуск pytest",
        "reportName": "UI Testing Playground",
        "buildName": datetime.now().astimezone().isoformat(timespec="seconds"),
        "buildOrder": build_order,
    }
    (directory / "executor.json").write_text(
        json.dumps(executor, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (directory / "environment.properties").write_text(
        f"Base.URL={settings.base_url}\n"
        f"Browser={settings.browser}\n"
        f"Headless={str(settings.headless).lower()}\n"
        f"OS={platform.system()} {platform.release()}\n"
        f"Python={platform.python_version()}\n"
        f"Ignore.HTTPS.Errors={str(settings.ignore_https_errors).lower()}\n"
        f"Action.Timeout.ms={settings.action_timeout_ms}\n"
        f"Navigation.Timeout.ms={settings.navigation_timeout_ms}\n"
        f"AJAX.Timeout.ms={settings.ajax_timeout_ms}\n",
        encoding="utf-8",
    )
