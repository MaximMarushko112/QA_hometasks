import allure
from playwright.sync_api import expect

from pages.base_page import BasePage


class AjaxDataPage(BasePage):
    path = "/ajax"
    title = "AJAX Data"

    def __init__(self, page, settings):
        super().__init__(page, settings)
        self.request_button = page.get_by_role("button", name="Button Triggering AJAX Request", exact=True)
        self.spinner = page.locator("#spinner")
        self.loaded_label = page.locator("#content p.bg-success")

    @allure.step("Запросить данные кнопкой AJAX")
    def request_data(self):
        self.request_button.click()
        return self

    @allure.step("Дождаться появления результата AJAX без фиксированной паузы")
    def wait_for_data(self):
        expect(self.loaded_label).to_be_visible(timeout=self.settings.ajax_timeout_ms)
        return self

    @allure.step("Нажать на текст полученного результата")
    def click_loaded_label(self):
        self.loaded_label.click()
        return self
