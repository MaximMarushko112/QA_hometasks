from uuid import uuid4

import allure
import pytest

from data.orders import WORKFLOW_STEPS
from schemas.responses import BOARD, ORDER, WORKFLOW
from tests.checks import assert_error, assert_json


pytestmark = [allure.epic("Pizza Delivery API"), allure.feature("Seminar workflow")]


def check_board(body, order_id, status, reached, next_command):
    assert body["id"] == order_id
    assert body["currentStatus"] == status
    assert body["totalAmount"] == 32
    assert body["currency"] == "EUR"
    assert body["deliveryZone"] == "CENTER"
    flags = ("paymentReceived", "cookingStarted", "courierAssigned", "delivered")
    assert [body[key] for key in flags] == [i < reached for i in range(4)]
    assert body["nextSuggestedCommand"] == next_command


@allure.title("Полный workflow: создание → оплата → кухня → курьер → доставка")
def test_full_workflow(api, order_factory):
    created = order_factory(workflow=True)
    order_id = created["orderId"]
    assert created["executedCommand"] == "CreateOrder"
    assert created["emittedEvent"] == "OrderCreated"
    assert created["currentStatus"] == "CREATED"
    assert created["policyName"] == "PaymentRequestedPolicy"
    assert created["suggestedNextCommand"] == "ReceivePayment"
    check_board(created["board"], order_id, "CREATED", 0, "ReceivePayment")
    assert assert_json(api.board(order_id), 200, BOARD) == created["board"]

    policies = ("KitchenStartPolicy", "CourierAssignmentPolicy", "DeliveryCompletionPolicy", "WorkflowCompleted")
    for reached, (path, command, event, status, next_command) in enumerate(WORKFLOW_STEPS, 1):
        result = assert_json(api.workflow_step(order_id, path), 200, WORKFLOW)
        assert result["orderId"] == order_id
        assert result["executedCommand"] == command
        assert result["emittedEvent"] == event
        assert result["currentStatus"] == status
        assert result["policyName"] == policies[reached - 1]
        assert result["suggestedNextCommand"] == next_command
        check_board(result["board"], order_id, status, reached, next_command)
        assert assert_json(api.board(order_id), 200, BOARD) == result["board"]
        assert assert_json(api.get_order(order_id), 200, ORDER)["status"] == status


@pytest.mark.parametrize("step", [s[0] for s in WORKFLOW_STEPS] + ["board"])
@pytest.mark.parametrize("order_id,expected", [(str(uuid4()), 404), ("not-a-uuid", 400)])
@allure.title("Workflow {step}: неизвестный/невалидный ID → {expected}")
def test_workflow_unknown_order(api, step, order_id, expected):
    path = f"/seminar/workflow/orders/{order_id}/{step}"
    response = api.board(order_id) if step == "board" else api.workflow_step(order_id, step)
    assert_error(response, expected, path)


@allure.title("Workflow: пустой список пицц → 400")
def test_workflow_invalid_payload(api, payload):
    payload["items"] = []
    assert_error(api.create_workflow_order(payload), 400, "/seminar/workflow/orders")
