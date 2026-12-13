import allure
from playwright.sync_api import expect

from pages.base_page import BasePage


class DynamicTablePage(BasePage):
    path = "/dynamictable"
    title = "Dynamic Table"

    def __init__(self, page, settings):
        super().__init__(page, settings)
        self.table = page.get_by_role("table", name="Tasks", exact=True)
        self.chrome_cpu_summary = page.locator("p.bg-warning")

    @allure.step("Прочитать {metric} процесса {process} по текущим заголовкам таблицы")
    def process_metric(self, process: str, metric: str) -> str:
        expect(self.table).to_be_visible()
        headers = self.table.get_by_role("columnheader").all_text_contents()
        if metric not in headers:
            raise AssertionError(f"Column {metric!r} is absent: {headers}")
        # Индекс каждый раз вычисляется по заголовку, порядок колонок не зафиксирован.
        index = headers.index(metric)
        row = self.table.get_by_role("row").filter(
            has=self.page.get_by_role("cell", name=process, exact=True)
        )
        expect(row).to_have_count(1)
        value = row.get_by_role("cell").nth(index).inner_text()
        allure.attach(f"headers={headers}\nprocess={process}\n{metric}={value}",
                      "Прочитанная метрика", allure.attachment_type.TEXT)
        return value
