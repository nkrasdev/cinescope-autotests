from datetime import UTC, datetime
from unittest.mock import Mock, patch

from tests.clients.users_api import UsersAPI
from tests.models.response_models import ErrorResponse, UsersPage
from tests.models.user_models import UpdatedUser, User


def _user_payload() -> dict[str, object]:
    return {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "user@example.com",
        "fullName": "Тестовый Пользователь",
        "roles": ["USER"],
        "verified": True,
        "banned": False,
        "createdAt": datetime.now(UTC).isoformat(),
    }


def _users_api() -> UsersAPI:
    session = Mock()
    session.headers = {}
    return UsersAPI(session=session, base_url="https://auth.example.test")


def test_get_users_parses_documented_page_envelope() -> None:
    users_api = _users_api()
    response = Mock(ok=True, status_code=200)
    response.json.return_value = {
        "users": [_user_payload()],
        "count": 1,
        "page": 1,
        "pageSize": 10,
        "pageCount": 1,
    }
    with patch.object(users_api, "get", return_value=response):
        users_page = users_api.get_users()

    assert isinstance(users_page, UsersPage)
    assert users_page.count == 1
    assert users_page.users[0].email == "user@example.com"


def test_edit_user_parses_response_without_inventing_missing_id() -> None:
    users_api = _users_api()
    response = Mock(ok=True, status_code=200)
    user_without_id = _user_payload()
    user_without_id.pop("id")
    response.json.return_value = user_without_id
    with patch.object(users_api, "patch", return_value=response):
        updated_user = users_api.edit_user(
            user_id="00000000-0000-0000-0000-000000000001",
            user_data={"banned": True},
        )

    assert isinstance(updated_user, UpdatedUser)
    assert not hasattr(updated_user, "id")


def test_delete_user_distinguishes_empty_success_from_deleted_user() -> None:
    client = _users_api()
    empty = Mock(status_code=200, content=b"")
    profile = Mock(status_code=200, content=b"{}")
    profile.json.return_value = _user_payload()

    with patch.object(client, "delete", side_effect=[empty, profile]):
        assert client.delete_user("1") is None
        deleted = client.delete_user("2")

    empty.json.assert_not_called()
    assert isinstance(deleted, User)
    assert deleted.id == _user_payload()["id"]


def test_delete_user_keeps_empty_error_response() -> None:
    client = _users_api()
    response = Mock(status_code=404, content=b"", text="", reason="Not Found")
    response.json.side_effect = ValueError()

    with patch.object(client, "delete", return_value=response):
        error = client.delete_user("1", expected_status=None)

    assert isinstance(error, ErrorResponse)
    assert error.status_code == 404
