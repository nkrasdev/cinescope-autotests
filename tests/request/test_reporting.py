from unittest.mock import Mock
from uuid import uuid4

import pytest

from tests.request.reporting import attach_request, attach_response


def test_request_allure_attachments_redact_sensitive_values(monkeypatch: pytest.MonkeyPatch) -> None:
    attachment_bodies: list[str] = []
    password = uuid4().hex

    monkeypatch.setattr(
        "tests.request.reporting.allure.attach",
        lambda body, **_: attachment_bodies.append(body),
    )

    attach_request(
        "POST",
        "https://example.test/login?email=user@example.com",
        {"email": "user@example.com", "page": 1},
        None,
        {"email": "user@example.com", "password": password, "card": {"cardNumber": "4242"}},
    )

    attachments = "\n".join(attachment_bodies)
    assert "user@example.com" not in attachments
    assert password not in attachments
    assert "4242" not in attachments
    assert "<redacted>" in attachments


def test_response_allure_attachment_redacts_sensitive_values(monkeypatch: pytest.MonkeyPatch) -> None:
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "accessToken": "raw-token",
        "user": {"email": "user@example.com", "id": "user-id"},
    }
    attachment_bodies: list[str] = []

    monkeypatch.setattr(
        "tests.request.reporting.allure.attach",
        lambda body, **_: attachment_bodies.append(body),
    )

    attach_response(response)

    attachments = "\n".join(attachment_bodies)
    assert "raw-token" not in attachments
    assert "user@example.com" not in attachments
    assert "user-id" in attachments


def test_mapping_form_is_redacted_before_serialization(monkeypatch: pytest.MonkeyPatch) -> None:
    attach = Mock()
    monkeypatch.setattr("tests.request.reporting.allure.attach", attach)
    password = uuid4().hex

    attach_request("POST", "https://example.test/user/alice%40example.com", None, {"password": password}, None)

    assert [call.kwargs["name"] for call in attach.call_args_list] == ["Строка запроса", "Поля формы"]
    for call in attach.call_args_list:
        assert "<redacted>" in call.kwargs["body"]
        assert "alice" not in call.kwargs["body"]
        assert password not in call.kwargs["body"]
