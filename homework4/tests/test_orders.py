from decimal import Decimal
from uuid import uuid4

import allure
import pytest

from data.orders import invalid_orders
from schemas.responses import ORDER, ORDER_LIST
from tests.checks import assert_error, assert_json


pytestmark = [allure.epic("Pizza Delivery API"), allure.feature("Заказы")]


@allure.title("Создание заказа: 201, Location, цена, UUID и сохранение данных")
def test_create_and_get_order(api, order_factory, payload):
    created = order_factory(payload)
    assert created["status"] == "CREATED"
    assert created["address"] == payload["address"]
    assert created["items"] == payload["items"]
    assert Decimal(str(created["totalAmount"])) == Decimal("32.00")
    assert created["currency"] == "EUR"
    assert created["deliveryZone"] == "CENTER"
    assert created["cancellationReason"] is None
    loaded = assert_json(api.get_order(created["id"]), 200, ORDER)
    assert loaded == created


@allure.title("POST /orders возвращает Location созданного ресурса")
def test_location_header(api, payload):
    response = api.create_order(payload)
    try:
        body = assert_json(response, 201, ORDER)
        assert response.headers["Location"] == f"/orders/{body['id']}"
        assert assert_json(api.request("GET", response.headers["Location"]), 200, ORDER) == body
    finally:
        if response.status_code == 201 and response.json().get("id"):
            api.remove_order(response.json()["id"], "API test cleanup")


@pytest.mark.parametrize("size,quantity,expected", [
    ("SMALL", 1, "8.00"), ("MEDIUM", 1, "10.00"), ("LARGE", 1, "12.00"),
    ("SMALL", 3, "24.00"), ("LARGE", 2, "24.00"),
])
@allure.title("Цена заказа: размер {size}, количество {quantity}")
def test_prices(order_factory, payload, size, quantity, expected):
    payload["items"] = [{"name": "Margherita", "size": size, "qty": quantity}]
    order = order_factory(payload)
    assert Decimal(str(order["totalAmount"])) == Decimal(expected)


@pytest.mark.parametrize("postcode,zone", [
    ("1012", "CENTER"), ("1199", "CENTER"), ("2012", "OUTSKIRTS"),
    (" 1012 ", "CENTER"),
])
@allure.title("Определение зоны доставки для индекса {postcode}")
def test_delivery_zone(order_factory, payload, postcode, zone):
    payload["address"]["postcode"] = postcode
    assert order_factory(payload)["deliveryZone"] == zone


@allure.title("Название и размер нормализуются; квартира необязательна")
def test_normalization_and_optional_apartment(api, order_factory, payload):
    payload["items"] = [{"name": "  Сырная 🍕  ", "size": " small ", "qty": 1}]
    del payload["address"]["apartment"]
    order = order_factory(payload)
    assert order["items"] == [{"name": "Сырная 🍕", "size": "SMALL", "qty": 1}]
    assert order["address"]["apartment"] is None
    assert assert_json(api.get_order(order["id"]), 200, ORDER) == order


@allure.title("Список заказов содержит созданный заказ и корректные summary-поля")
def test_list_orders(api, order_factory):
    order = order_factory()
    orders = assert_json(api.list_orders(), 200, ORDER_LIST)
    matches = [item for item in orders if item["id"] == order["id"]]
    assert len(matches) == 1
    assert matches[0] == {k: order[k] for k in (
        "id", "status", "totalAmount", "currency", "deliveryZone")}


@pytest.mark.parametrize("case,payload", invalid_orders(), ids=lambda value: value if isinstance(value, str) else None)
@allure.title("Невалидный заказ: {case} → 400, структура ошибки, заказ не создан")
def test_invalid_order(api, case, payload):
    before = {o["id"] for o in assert_json(api.list_orders(), 200, ORDER_LIST)}
    response = api.create_order(payload)
    assert_error(response, 400, "/orders")
    after = {o["id"] for o in assert_json(api.list_orders(), 200, ORDER_LIST)}
    # Запуск последовательный на отдельном стенде, без сторонних писателей.
    assert before == after


@pytest.mark.parametrize("order_id,expected", [(str(uuid4()), 404), ("not-a-uuid", 400)])
@allure.title("Чтение отсутствующего/невалидного ID → {expected}")
def test_get_unknown_order(api, order_id, expected):
    assert_error(api.get_order(order_id), expected, f"/orders/{order_id}")
