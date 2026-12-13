import allure

from pages.base_page import BasePage


class TextInputPage(BasePage):
    path = "/textinput"
    title = "Text Input"

    def __init__(self, page, settings):
        super().__init__(page, settings)
        self.name_input = page.get_by_label("Set New Button Name", exact=True)
        # Имя кнопки меняется, поэтому для неё используется стабильный ID.
        self.rename_button = page.locator("#updatingButton")

    @allure.step("Ввести имя кнопки: {name}")
    def enter_name(self, name: str):
        self.name_input.click()
        self.name_input.press("ControlOrMeta+A")
        self.name_input.press("Backspace")
        # Последовательный ввод создаёт события клавиатуры/input.
        self.name_input.press_sequentially(name)
        return self

    @allure.step("Применить введённое имя кнопки")
    def apply_name(self):
        # Клик переводит фокус из input, вызывая change перед обработчиком click.
        self.rename_button.click()
        return self
