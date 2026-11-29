"""Фабрики возвращают новые объекты, параметризация не разделяет mutable data."""
from copy import deepcopy
from uuid import uuid4


STATUSES = ("CREATED", "PAID", "COOKING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED")
ACTIVE_FLOW = STATUSES[:5]
UNIT_PRICES = {"SMALL": 8, "MEDIUM": 10, "LARGE": 12}
ALLOWED_TRANSITIONS = {
    "CREATED": {"PAID", "CANCELLED"},
    "PAID": {"COOKING", "CANCELLED"},
    "COOKING": {"OUT_FOR_DELIVERY", "CANCELLED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}
WORKFLOW_STEPS = (
    ("payment-received", "ReceivePayment", "PaymentReceived", "PAID", "StartCooking"),
    ("start-cooking", "StartCooking", "CookingStarted", "COOKING", "AssignCourier"),
    ("assign-courier", "AssignCourier", "CourierAssigned", "OUT_FOR_DELIVERY", "DeliverOrder"),
    ("deliver", "DeliverOrder", "OrderDelivered", "DELIVERED", "None"),
)


def valid_order():
    return {
        "address": {"city": "Amsterdam", "street": "Damrak", "house": "1",
                    "apartment": "12", "postcode": "1012"},
        "items": [{"name": f"api-test-{uuid4().hex[:12]}", "size": "MEDIUM", "qty": 2},
                  {"name": "Pepperoni", "size": "LARGE", "qty": 1}],
    }


def changed(payload, path, value, *, remove=False):
    result = deepcopy(payload)
    target = result
    for key in path[:-1]:
        target = target[key]
    if remove:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return result


def invalid_orders():
    base = valid_order()
    cases = []
    for key in ("address", "items"):
        for label, value, remove in (("missing", None, True), ("null", None, False)):
            cases.append((f"{key}-{label}", changed(base, (key,), value, remove=remove)))
    cases += [("items-empty", changed(base, ("items",), [])),
              ("item-null", changed(base, ("items", 0), None))]
    for field in ("city", "street", "house", "postcode"):
        for label, value in (("empty", ""), ("blank", "  "), ("null", None)):
            cases.append((f"{field}-{label}", changed(base, ("address", field), value)))
        cases.append((f"{field}-missing", changed(base, ("address", field), None, remove=True)))
    for field in ("name", "size"):
        for label, value in (("empty", ""), ("blank", "  "), ("null", None)):
            cases.append((f"item-{field}-{label}", changed(base, ("items", 0, field), value)))
        cases.append((f"item-{field}-missing", changed(base, ("items", 0, field), None, remove=True)))
    for value in (0, -1):
        cases.append((f"qty-{value}", changed(base, ("items", 0, "qty"), value)))
    cases.append(("qty-missing", changed(base, ("items", 0, "qty"), None, remove=True)))
    cases.append(("size-unknown", changed(base, ("items", 0, "size"), "XL")))
    return cases
