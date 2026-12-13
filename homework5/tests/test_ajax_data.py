import allure
from playwright.sync_api import expect


pytestmark = [
    allure.parent_suite("AJAX Data"),
    allure.suite("Загрузка данных"),
    allure.feature("AJAX Data"),
]


@allure.title("AJAX Data: дождаться загрузки данных и нажать на полученный текст")
def test_ajax_data_is_loaded_and_clickable(ajax_data_page):
    screen = ajax_data_page.open()
    with allure.step("До запроса результат отсутствует, индикатор загрузки скрыт"):
        expect(screen.loaded_label).to_have_count(0)
        expect(screen.spinner).to_be_hidden()
    screen.request_data()
    with allure.step("Во время AJAX-запроса виден индикатор загрузки"):
        expect(screen.spinner).to_be_visible()
    screen.wait_for_data()
    with allure.step("Проверить текст результата и завершение загрузки"):
        expect(screen.loaded_label).to_have_count(1)
        expect(screen.loaded_label).to_have_text("Data loaded with AJAX get request.")
        expect(screen.spinner).to_be_hidden()
    screen.click_loaded_label()
    expect(screen.loaded_label).to_be_visible()
