from uuid import uuid4

import allure
import pytest

from data.orders import ALLOWED_TRANSITIONS, STATUSES
from schemas.responses import ORDER
from tests.checks import assert_error, assert_json


pytestmark = [allure.epic("Pizza Delivery API"), allure.feature("Статусы")]
TRANSITIONS = [(source, target) for source in STATUSES for target in STATUSES]


@pytest.mark.parametrize("source,target", TRANSITIONS)
@allure.title("Переход статуса {source} → {target}")
def test_transition_matrix(api, order_factory, source, target):
    created = order_factory(status=source)
    order_id = created["id"]
    before = assert_json(api.get_order(order_id), 200, ORDER)
    response = api.change_status(order_id, target)
    if target in ALLOWED_TRANSITIONS[source]:
        updated = assert_json(response, 200, ORDER)
        assert updated == {**before, "status": target}
        assert assert_json(api.get_order(order_id), 200, ORDER) == updated
    else:
        assert_error(response, 409, f"/orders/{order_id}/status", "Illegal status transition")
        assert assert_json(api.get_order(order_id), 200, ORDER) == before


@pytest.mark.parametrize("status", ["", "   ", "UNKNOWN"])
@allure.title("Невалидный статус {status} → 400 без изменения заказа")
def test_invalid_status(api, order_factory, status):
    before = order_factory()
    order_id = before["id"]
    assert_error(api.change_status(order_id, status), 400, f"/orders/{order_id}/status")
    assert assert_json(api.get_order(order_id), 200, ORDER) == before


@allure.title("Регистр и пробелы в названии статуса нормализуются")
def test_status_normalization(api, order_factory):
    order_id = order_factory()["id"]
    assert assert_json(api.change_status(order_id, " paid "), 200, ORDER)["status"] == "PAID"


@pytest.mark.parametrize("order_id,expected", [(str(uuid4()), 404), ("not-a-uuid", 400)])
@allure.title("Смена статуса отсутствующего/невалидного ID → {expected}")
def test_patch_unknown_order(api, order_id, expected):
    assert_error(api.change_status(order_id, "PAID"), expected, f"/orders/{order_id}/status")
