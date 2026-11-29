"""Независимые JSON Schema: обязательные поля, типы, UUID и datetime."""
from data.orders import STATUSES


def obj(properties, required=None):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required}


TEXT = {"type": "string", "minLength": 1}
UUID = {"type": "string", "format": "uuid"}
NULLABLE_TEXT = {"type": ["string", "null"]}
STATUS = {"type": "string", "enum": list(STATUSES)}
AMOUNT = {"type": "number", "minimum": 0}
ADDRESS = obj({"city": TEXT, "street": TEXT, "house": TEXT,
               "apartment": NULLABLE_TEXT, "postcode": TEXT})
ITEM = obj({"name": TEXT, "size": {"enum": ["SMALL", "MEDIUM", "LARGE"]},
            "qty": {"type": "integer", "minimum": 1}})
SUMMARY = obj({"id": UUID, "status": STATUS, "totalAmount": AMOUNT,
               "currency": {"const": "EUR"},
               "deliveryZone": {"enum": ["CENTER", "OUTSKIRTS"]}})
ORDER = obj({**SUMMARY["properties"], "address": ADDRESS,
             "items": {"type": "array", "minItems": 1, "items": ITEM},
             "cancellationReason": NULLABLE_TEXT})
ORDER_LIST = {"type": "array", "items": SUMMARY}
ERROR = obj({"timestamp": {"type": "string", "format": "date-time"},
             "status": {"type": "integer", "minimum": 400, "maximum": 599},
             "error": TEXT, "message": TEXT, "path": TEXT})
BOARD = obj({"id": UUID, "currentStatus": STATUS, "totalAmount": AMOUNT,
             "currency": {"const": "EUR"},
             "deliveryZone": {"enum": ["CENTER", "OUTSKIRTS"]},
             **{name: {"type": "boolean"} for name in (
                 "paymentReceived", "cookingStarted", "courierAssigned", "delivered")},
             "nextSuggestedCommand": TEXT})
WORKFLOW = obj({"orderId": UUID, "executedCommand": TEXT, "emittedEvent": TEXT,
                "currentStatus": STATUS, "policyName": TEXT,
                "suggestedNextCommand": TEXT, "explanation": TEXT, "board": BOARD})
