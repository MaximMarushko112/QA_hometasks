from http import HTTPStatus

import allure
from jsonschema import Draft202012Validator, FormatChecker

from schemas.responses import ERROR


def assert_json(response, status, schema):
    with allure.step(f"Проверить HTTP {status}, Content-Type и JSON Schema"):
        assert response.status_code == status, (
            f"{response.request.method} {response.url}: expected {status}, "
            f"got {response.status_code}\n{response.text}"
        )
        assert response.headers.get("Content-Type", "").split(";")[0] == "application/json"
        body = response.json()
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(body)
        return body


def assert_error(response, status, path, message_part=None):
    body = assert_json(response, status, ERROR)
    assert body["status"] == status
    assert body["error"] == HTTPStatus(status).phrase
    assert body["path"] == path
    if message_part:
        assert message_part in body["message"]
    return body


def assert_no_content(response):
    assert response.status_code == 204, response.text
    assert response.content == b""
