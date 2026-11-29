"""Ожидания описывают корректный контракт, а не закрепляют HTTP 500 как норму.

    Все xfail строгие: исправление приложения даст XPASS и потребует пересмотра
    маркировки. --runxfail позволяет получить обычные падения этих тестов.
"""
import allure
import pytest

from schemas.responses import ORDER
from tests.checks import assert_error, assert_json


pytestmark = [allure.epic("Pizza Delivery API"), allure.feature("Известные дефекты"), pytest.mark.known_bug]


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/orders", '{"address":'),
    ("POST", "/orders", ""),
    ("POST", "/orders", '{"items": "wrong-type"}'),
])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="BUG-01: ошибка чтения тела запроса превращается в 500 вместо 400")
@allure.title("BUG-01: повреждённое/пустое/неверно типизированное тело → 400")
def test_invalid_request_body(api, method, path, body):
    assert_error(api.request(method, path, data=body, headers={"Content-Type": "application/json"}), 400, path)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="BUG-01: ошибка чтения тела запроса превращается в 500 вместо 400")
@allure.title("BUG-01: строка вместо числового qty → 400")
def test_invalid_quantity_type(api, payload):
    payload["items"][0]["qty"] = "many"
    assert_error(api.create_order(payload), 400, "/orders")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="BUG-01: ошибка чтения тела запроса превращается в 500 вместо 400")
@allure.title("BUG-01: некорректный JSON при смене статуса → 400")
def test_malformed_status_body(api, order_factory):
    order_id = order_factory()["id"]
    path = f"/orders/{order_id}/status"
    assert_error(api.request("PATCH", path, data='{"status":', headers={"Content-Type": "application/json"}), 400, path)


@pytest.mark.parametrize("body", [{}, {"status": None}], ids=["missing-status", "null-status"])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="BUG-03: null status вызывает NullPointerException и HTTP 500 вместо 400")
@allure.title("BUG-03: отсутствующий/null status → 400 без изменения заказа")
def test_missing_or_null_status(api, order_factory, body):
    before = order_factory()
    order_id = before["id"]
    path = f"/orders/{order_id}/status"
    response = api.request("PATCH", path, json=body)
    assert assert_json(api.get_order(order_id), 200, ORDER) == before
    assert_error(response, 400, path)


@pytest.mark.parametrize("step", ["start-cooking", "assign-courier", "deliver"])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="BUG-02: запрещённый переход workflow возвращает 500 вместо 409")
@allure.title("BUG-02: {step} из CREATED → 409, заказ не изменён")
def test_workflow_forbidden_transition(api, order_factory, step):
    created = order_factory(workflow=True)
    order_id = created["orderId"]
    before = assert_json(api.get_order(order_id), 200, ORDER)
    response = api.workflow_step(order_id, step)
    # Проверка отсутствия побочного эффекта выполняется даже при неверном коде.
    assert assert_json(api.get_order(order_id), 200, ORDER) == before
    assert_error(response, 409, f"/seminar/workflow/orders/{order_id}/{step}")
