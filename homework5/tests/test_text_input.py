import allure
import pytest
from playwright.sync_api import expect

from data.button_names import BUTTON_NAMES


pytestmark = [
    allure.parent_suite("Text Input"),
    allure.suite("Переименование кнопки"),
    allure.feature("Text Input"),
]


@pytest.mark.parametrize("name", [value for value, _ in BUTTON_NAMES], ids=[label for _, label in BUTTON_NAMES])
@allure.title("Text Input: имя кнопки меняется на введённый текст — {name}")
def test_button_is_renamed(text_input_page, name):
    screen = text_input_page.open()
    screen.enter_name(name).apply_name()
    with allure.step("Проверить точное имя кнопки и сохранение текста в поле"):
        expect(screen.rename_button).to_have_text(name)
        expect(screen.name_input).to_have_value(name)


@allure.title("Text Input: повторное переименование заменяет предыдущее имя")
def test_button_can_be_renamed_twice(text_input_page):
    screen = text_input_page.open()
    screen.enter_name("First name").apply_name()
    expect(screen.rename_button).to_have_text("First name")
    screen.enter_name("Second name").apply_name()
    with allure.step("Проверить, что текст заменён, а не дописан"):
        expect(screen.rename_button).to_have_text("Second name")
        expect(screen.name_input).to_have_value("Second name")


@allure.title("Text Input: пустой ввод не меняет существующее имя кнопки")
def test_empty_name_keeps_previous_button_name(text_input_page):
    screen = text_input_page.open()
    screen.enter_name("Keep this name").apply_name()
    expect(screen.rename_button).to_have_text("Keep this name")
    screen.enter_name("").apply_name()
    with allure.step("Проверить пустое поле и неизменное имя кнопки"):
        expect(screen.name_input).to_have_value("")
        expect(screen.rename_button).to_have_text("Keep this name")
