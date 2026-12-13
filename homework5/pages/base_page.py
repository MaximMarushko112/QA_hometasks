import allure
from playwright.sync_api import Page, expect

from config.settings import Settings


class BasePage:
    """Общая навигация. Производные страницы скрывают локаторы и действия."""
    path = ""
    title = ""

    def __init__(self, page: Page, settings: Settings):
        self.page = page
        self.settings = settings

    @allure.step("Открыть страницу задачи")
    def open(self):
        allure.attach(f"{self.title}: {self.path}", "Page", allure.attachment_type.TEXT)
        response = self.page.goto(f"{self.settings.base_url}{self.path}", wait_until="load")
        if response is None or response.status != 200:
            raise AssertionError(f"Page {self.path} returned HTTP {response.status if response else 'no response'}")
        expect(self.page.get_by_role("heading", name=self.title, exact=True)).to_be_visible()
        return self

    @allure.step("Перезагрузить страницу задачи")
    def reload(self):
        response = self.page.reload(wait_until="load")
        if response is None or response.status != 200:
            raise AssertionError(f"Reload {self.path} failed")
        expect(self.page.get_by_role("heading", name=self.title, exact=True)).to_be_visible()
        return self
