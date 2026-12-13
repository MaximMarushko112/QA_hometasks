"""Simple Factory: выбор BrowserType и создание браузера в одном месте."""
from playwright.sync_api import Browser, Playwright

from config.settings import Settings


class BrowserFactory:
    @staticmethod
    def create(playwright: Playwright, settings: Settings) -> Browser:
        browser_types = {
            "chromium": playwright.chromium,
            "firefox": playwright.firefox,
            "webkit": playwright.webkit,
        }
        options = {"headless": settings.headless}
        if settings.proxy:
            options["proxy"] = {"server": settings.proxy}
        return browser_types[settings.browser].launch(**options)
