from unittest.mock import Mock, patch

import pytest

from tests.clients.auth_api import AuthAPI
from tests.models.response_models import ErrorResponse, LogoutResponse


@pytest.mark.parametrize("text", ["OK", '{"message": "OK"}'])
def test_logout_accepts_plain_text_and_json(text: str) -> None:
    client = AuthAPI(session=Mock(headers={}), base_url="https://example.test")
    response = Mock(status_code=200, text=text)
    if text == "OK":
        response.json.side_effect = ValueError()
    else:
        response.json.return_value = {"message": "OK"}

    with patch.object(client, "get", return_value=response):
        result = client.logout()

    assert result == LogoutResponse(message="OK")


def test_logout_does_not_treat_error_as_success() -> None:
    client = AuthAPI(session=Mock(headers={}), base_url="https://example.test")
    response = Mock(status_code=401, text="OK")
    response.json.side_effect = ValueError()
    with patch.object(client, "get", return_value=response):
        result = client.logout(expected_status=401)

    assert isinstance(result, ErrorResponse)
    assert result.status_code == 401
