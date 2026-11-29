import warnings
from pathlib import Path

import allure
import pytest
import requests

from api.client import PizzaApi
from config.settings import Settings
from data.orders import ACTIVE_FLOW, valid_order
from schemas.responses import ORDER, WORKFLOW
from tests.checks import assert_json


@pytest.fixture(scope="session")
def settings():
    return Settings.from_env()


@pytest.fixture(scope="session")
def api(settings):
    client = PizzaApi(settings)
    try:
        response = client.list_orders()
        if response.status_code != 200:
            pytest.fail(f"API not ready: GET /orders returned {response.status_code}")
        yield client
    except requests.RequestException as exc:
        pytest.fail(f"API unavailable at {settings.base_url}; start the app first. {exc}")
    finally:
        client.close()


@pytest.fixture
def payload():
    return valid_order()


@pytest.fixture
def order_factory(api):
    """Создать собственные заказы и удалить доступные для очистки через API.

    Доставленные/переданные курьеру заказы API удалять запрещает: они остаются
    на выделенном тестовом стенде. Чужие заказы никогда не затрагиваются.
    """
    created = []

    def create(payload=None, status="CREATED", workflow=False):
        request = valid_order() if payload is None else payload
        response = api.create_workflow_order(request) if workflow else api.create_order(request)
        # Регистрируем ID до assertions, чтобы попытаться очистить и при дефекте схемы.
        if response.status_code in (200, 201):
            raw = response.json()
            order_id = raw.get("orderId") if workflow else raw.get("id")
            if order_id:
                created.append(order_id)
        body = assert_json(response, 200 if workflow else 201, WORKFLOW if workflow else ORDER)
        order_id = body["orderId"] if workflow else body["id"]
        if status == "CANCELLED":
            assert_json(api.change_status(order_id, status), 200, ORDER)
        elif status != "CREATED":
            for next_status in ACTIVE_FLOW[1:ACTIVE_FLOW.index(status) + 1]:
                assert_json(api.change_status(order_id, next_status), 200, ORDER)
        return body

    yield create

    with allure.step("Очистка созданных этим тестом заказов"):
        for order_id in created:
            try:
                response = api.get_order(order_id)
                if response.status_code == 404:
                    continue
                response.raise_for_status()
                body = response.json()
                if body["status"] in {"OUT_FOR_DELIVERY", "DELIVERED"}:
                    allure.attach(order_id, "Остался терминальный тестовый заказ", allure.attachment_type.TEXT)
                    continue
                # PATCH -> CANCELLED не сохраняет причину, такой заказ удалить через API нельзя.
                if body["status"] == "CANCELLED" and not body["cancellationReason"]:
                    continue
                reason = body["cancellationReason"] or "API test cleanup"
                removed = api.remove_order(order_id, reason)
                if removed.status_code != 204:
                    warnings.warn(f"Cleanup failed for {order_id}: {removed.status_code}")
            except requests.RequestException as exc:
                warnings.warn(f"Cleanup failed for {order_id}: {exc}")


@pytest.fixture(scope="session", autouse=True)
def report_environment(request, settings):
    result_dir = request.config.getoption("allure_report_dir")
    if result_dir:
        directory = Path(result_dir)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "environment.properties").write_text(
            f"Base.URL={settings.base_url}\n"
            "Application=NZRV-88/TestProject\n"
            "Application.Commit=a43ef6f79f6fcbb27b6710fd61cfa756ee4ee2d0\n",
            encoding="utf-8",
        )
