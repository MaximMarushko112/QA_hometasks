import re

import allure
from playwright.sync_api import expect


pytestmark = [
    allure.parent_suite("Dynamic Table"),
    allure.suite("Сверка показателя CPU"),
    allure.feature("Dynamic Table"),
]


@allure.title("Dynamic Table: CPU Chrome совпадает с жёлтой плашкой после перезагрузок")
def test_chrome_cpu_matches_summary_after_reload(dynamic_table_page):
    screen = dynamic_table_page.open()
    for iteration in range(3):
        with allure.step(f"Проверка таблицы, загрузка №{iteration + 1}"):
            cpu = screen.process_metric("Chrome", "CPU")
            assert re.fullmatch(r"\d+(?:\.\d+)?%", cpu), f"Unexpected CPU value: {cpu!r}"
            assert 0 <= float(cpu.removesuffix("%")) <= 100, f"CPU вне диапазона 0–100%: {cpu!r}"
            expect(screen.chrome_cpu_summary).to_have_text(f"Chrome CPU: {cpu}")
        if iteration < 2:
            screen.reload()
