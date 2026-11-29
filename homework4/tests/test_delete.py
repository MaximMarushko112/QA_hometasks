from uuid import uuid4

import allure
import pytest

from schemas.responses import ORDER, ORDER_LIST
from tests.checks import assert_error, assert_json, assert_no_content


pytestmark = [allure.epic("Pizza Delivery API"), allure.feature("Отмена и удаление")]


@pytest.mark.parametrize("status", ["CREATED", "PAID", "COOKING"])
@allure.title("Отмена заказа в статусе {status}: 204, причина сохранена, заказ остаётся")
def test_cancel_order(api, order_factory, status):
    order_id = order_factory(status=status)["id"]
    before = assert_json(api.get_order(order_id), 200, ORDER)
    assert_no_content(api.cancel_order(order_id, "  Ошибка в адресе  "))
    after = assert_json(api.get_order(order_id), 200, ORDER)
    assert after == {**before, "status": "CANCELLED", "cancellationReason": "Ошибка в адресе"}
    assert any(o["id"] == order_id and o["status"] == "CANCELLED"
               for o in assert_json(api.list_orders(), 200, ORDER_LIST))


@allure.title("Повторная отмена: та же причина → 204, другая → 409")
def test_cancel_idempotency(api, order_factory):
    order_id = order_factory()["id"]
    assert_no_content(api.cancel_order(order_id, "Ошибка"))
    before = assert_json(api.get_order(order_id), 200, ORDER)
    assert_no_content(api.cancel_order(order_id, "  Ошибка  "))
    assert_error(api.cancel_order(order_id, "Другая причина"), 409, f"/orders/{order_id}")
    assert assert_json(api.get_order(order_id), 200, ORDER) == before


@pytest.mark.parametrize("operation", ["cancel", "remove"])
@pytest.mark.parametrize("reason", ["Я", "Я" * 1000, "  Я  "])
@allure.title("{operation}: допустимая граница длины причины")
def test_reason_valid_boundaries(api, order_factory, operation, reason):
    order_id = order_factory()["id"]
    method = api.cancel_order if operation == "cancel" else api.remove_order
    assert_no_content(method(order_id, reason))
    if operation == "cancel":
        assert assert_json(api.get_order(order_id), 200, ORDER)["cancellationReason"] == reason.strip()
    else:
        assert_error(api.get_order(order_id), 404, f"/orders/{order_id}")


@pytest.mark.parametrize("operation", ["cancel", "remove"])
@pytest.mark.parametrize("reason", ["", "   ", "Я" * 1001, None],
                         ids=["empty", "whitespace", "1001-characters", "missing"])
@allure.title("{operation}: невалидная причина → 400, заказ не изменён")
def test_reason_invalid_boundaries(api, order_factory, operation, reason):
    before = order_factory()
    order_id = before["id"]
    method = api.cancel_order if operation == "cancel" else api.remove_order
    path = f"/orders/{order_id}" + ("/remove" if operation == "remove" else "")
    assert_error(method(order_id, reason), 400, path)
    assert assert_json(api.get_order(order_id), 200, ORDER) == before


@pytest.mark.parametrize("operation", ["cancel", "remove"])
@pytest.mark.parametrize("status", ["OUT_FOR_DELIVERY", "DELIVERED"])
@allure.title("{operation} запрещён для {status}: 409, состояние сохранено")
def test_delete_forbidden_status(api, order_factory, operation, status):
    order_id = order_factory(status=status)["id"]
    before = assert_json(api.get_order(order_id), 200, ORDER)
    method = api.cancel_order if operation == "cancel" else api.remove_order
    path = f"/orders/{order_id}" + ("/remove" if operation == "remove" else "")
    assert_error(method(order_id, "Ошибочный заказ"), 409, path)
    assert assert_json(api.get_order(order_id), 200, ORDER) == before


@pytest.mark.parametrize("status", ["CREATED", "PAID", "COOKING"])
@allure.title("Полное удаление заказа {status}: 204, GET → 404, исчезновение из списка")
def test_remove_order(api, order_factory, status):
    order_id = order_factory(status=status)["id"]
    assert_no_content(api.remove_order(order_id, "Ошибочный заказ"))
    assert_error(api.get_order(order_id), 404, f"/orders/{order_id}")
    assert all(o["id"] != order_id for o in assert_json(api.list_orders(), 200, ORDER_LIST))
    assert_error(api.remove_order(order_id, "Ошибочный заказ"), 404, f"/orders/{order_id}/remove")


@allure.title("Удаление отменённого заказа требует совпадения сохранённой причины")
def test_remove_cancelled_order(api, order_factory):
    order_id = order_factory()["id"]
    assert_no_content(api.cancel_order(order_id, "Ошибка"))
    before = assert_json(api.get_order(order_id), 200, ORDER)
    assert_error(api.remove_order(order_id, "Другая причина"), 409, f"/orders/{order_id}/remove")
    assert assert_json(api.get_order(order_id), 200, ORDER) == before
    assert_no_content(api.remove_order(order_id, "  Ошибка  "))
    assert_error(api.get_order(order_id), 404, f"/orders/{order_id}")


@pytest.mark.parametrize("operation", ["cancel", "remove"])
@pytest.mark.parametrize("order_id,expected", [(str(uuid4()), 404), ("not-a-uuid", 400)])
@allure.title("{operation}: неизвестный/невалидный ID → {expected}")
def test_delete_unknown_order(api, operation, order_id, expected):
    method = api.cancel_order if operation == "cancel" else api.remove_order
    path = f"/orders/{order_id}" + ("/remove" if operation == "remove" else "")
    assert_error(method(order_id, "Ошибка"), expected, path)
