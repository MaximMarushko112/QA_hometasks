"""Конфигурация запуска. В тестах нет URL, параметров браузера и тайм-аутов."""
import os
from dataclasses import dataclass
from urllib.parse import urlparse


def boolean_env(name: str, default: str) -> bool:
    value = os.getenv(name, default).lower()
    if value not in {"true", "false", "1", "0"}:
        raise ValueError(f"{name} must be true/false or 1/0")
    return value in {"true", "1"}


@dataclass(frozen=True)
class Settings:
    base_url: str
    browser: str
    headless: bool
    action_timeout_ms: int
    navigation_timeout_ms: int
    ajax_timeout_ms: int
    proxy: str | None
    ignore_https_errors: bool

    @classmethod
    def from_env(cls):
        url = os.getenv("BASE_URL", "http://www.uitestingplayground.com").rstrip("/")
        if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).netloc:
            raise ValueError("BASE_URL must be an absolute HTTP(S) URL")
        browser = os.getenv("BROWSER", "chromium").lower()
        if browser not in {"chromium", "firefox", "webkit"}:
            raise ValueError("BROWSER must be chromium, firefox or webkit")
        timeouts = [int(os.getenv(name, default)) for name, default in (
            ("ACTION_TIMEOUT_MS", "15000"),
            ("NAVIGATION_TIMEOUT_MS", "60000"),
            ("AJAX_TIMEOUT_MS", "60000"),
        )]
        if any(value <= 0 for value in timeouts):
            raise ValueError("All timeouts must be positive")
        return cls(url, browser, boolean_env("HEADLESS", "true"), *timeouts,
                   os.getenv("BROWSER_PROXY") or None,
                   boolean_env("IGNORE_HTTPS_ERRORS", "false"))
