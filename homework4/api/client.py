"""HTTP-транспорт и методы API. Ожидания и asserts остаются в тестах."""
import json

import allure
import requests


class PizzaApi:
    def __init__(self, settings):
        self.settings = settings
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        # Локальные HTTP-запросы не должны зависеть от системного proxy.
        self.session.trust_env = False

    def close(self):
        self.session.close()

    def request(self, method, path, **kwargs):
        with allure.step(f"{method} {path}"):
            request_data = {k: v for k, v in kwargs.items() if k in {"json", "data", "params", "headers"}}
            allure.attach(json.dumps(request_data, ensure_ascii=False, indent=2),
                          "Request", allure.attachment_type.JSON)
            response = self.session.request(
                method, f"{self.settings.base_url}{path}",
                timeout=self.settings.timeout, allow_redirects=False, **kwargs,
            )
            allure.attach(
                f"HTTP {response.status_code}\n{dict(response.headers)}\n\n{response.text}",
                "Response", allure.attachment_type.TEXT,
            )
            return response

    def create_order(self, payload):
        return self.request("POST", "/orders", json=payload)

    def get_order(self, order_id):
        return self.request("GET", f"/orders/{order_id}")

    def list_orders(self):
        return self.request("GET", "/orders")

    def change_status(self, order_id, status):
        return self.request("PATCH", f"/orders/{order_id}/status", json={"status": status})

    def cancel_order(self, order_id, reason):
        return self.request("DELETE", f"/orders/{order_id}", params={"reason": reason})

    def remove_order(self, order_id, reason):
        return self.request("DELETE", f"/orders/{order_id}/remove", params={"reason": reason})

    def create_workflow_order(self, payload):
        return self.request("POST", "/seminar/workflow/orders", json=payload)

    def workflow_step(self, order_id, step):
        return self.request("POST", f"/seminar/workflow/orders/{order_id}/{step}")

    def board(self, order_id):
        return self.request("GET", f"/seminar/workflow/orders/{order_id}/board")
