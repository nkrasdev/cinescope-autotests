"""HTTP attachments for Allure. Only sanitized values reach the report."""

import json
from collections.abc import Mapping
from typing import Any

import allure
import requests

from tests.utils.sensitive_data import redact_data, sanitize_body, sanitize_url


def _attach_json(name: str, payload: Any) -> None:
    body = json.dumps(redact_data(payload), indent=2, ensure_ascii=False, default=str)
    allure.attach(body=body, name=name, attachment_type=allure.attachment_type.JSON)


def _attach_text(name: str, text: str) -> None:
    allure.attach(body=text, name=name, attachment_type=allure.attachment_type.TEXT)


def attach_request(
    method: str,
    url: str,
    params: Mapping[str, Any] | None,
    data: Any,
    json_data: Any,
) -> None:
    _attach_text("Строка запроса", f"{method} {sanitize_url(url)}")
    if params is not None:
        _attach_json("Параметры запроса", params)
    if json_data is not None:
        _attach_json("Тело запроса", json_data)
    if isinstance(data, Mapping):
        _attach_json("Поля формы", data)
    elif data is not None:
        raw = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)
        _attach_text("Тело запроса", sanitize_body(raw))


def attach_response(response: requests.Response) -> None:
    _attach_text("Код ответа", str(response.status_code))
    try:
        payload = response.json()
    except ValueError:
        _attach_text("Тело ответа", sanitize_body(response.text))
    else:
        _attach_json("Тело ответа", payload)
