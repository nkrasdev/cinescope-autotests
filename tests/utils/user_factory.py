from dataclasses import dataclass, field
from typing import Any

from faker import Faker

from tests.clients.api_manager import ApiManager
from tests.models.request_models import UserCreate
from tests.models.user_models import User
from tests.utils.data_generator import UserDataGenerator
from tests.utils.resource_cleanup import ResourceRegistry


@dataclass(frozen=True, slots=True)
class CreatedUser:
    user: User
    credentials: UserCreate = field(repr=False)
    request_payload: dict[str, Any] = field(repr=False)


def _user_registry(owner: str, cleanup_api_manager: ApiManager) -> ResourceRegistry[str]:
    return ResourceRegistry(
        owner=owner,
        resource="user",
        delete=lambda user_id: cleanup_api_manager.users_api.delete_user(user_id, expected_status=None),
    )


class AdminUserFactory:
    """Create admin-managed users and clean them up after a test."""

    def __init__(self, api_manager: ApiManager, faker: Faker) -> None:
        self._api_manager = api_manager
        self._faker = faker
        self._registry = _user_registry("admin_user_factory", api_manager)
        self.mark_deleted = self._registry.mark_deleted
        self.cleanup = self._registry.cleanup

    def create(
        self,
        *,
        verified: bool = True,
        banned: bool = False,
        roles: list[str] | None = None,
    ) -> CreatedUser:
        credentials, _ = UserDataGenerator.generate_user_payload(self._faker)
        request_payload = credentials.model_dump(by_alias=True)
        request_payload.update({"verified": verified, "banned": banned})
        if roles is not None:
            request_payload["roles"] = roles

        response = self._api_manager.users_api.create_user(request_payload, expected_status=201)
        if not isinstance(response, User):
            raise AssertionError(f"Создание пользователя вернуло {type(response).__name__} вместо User")

        self._registry.track(response.id)
        return CreatedUser(user=response, credentials=credentials, request_payload=request_payload)


class RegisteredUserFactory:
    """Register users through the public API and clean them up through the admin API."""

    def __init__(
        self,
        registration_api_manager: ApiManager,
        cleanup_api_manager: ApiManager,
        faker: Faker,
    ) -> None:
        self._registration_api_manager = registration_api_manager
        self._faker = faker
        self._registry = _user_registry("registered_user_factory", cleanup_api_manager)
        self.mark_deleted = self._registry.mark_deleted
        self.cleanup = self._registry.cleanup

    def create(self) -> CreatedUser:
        credentials, password_repeat = UserDataGenerator.generate_user_payload(self._faker)
        request_payload = credentials.model_dump(by_alias=True)
        request_payload["passwordRepeat"] = password_repeat

        response = self._registration_api_manager.auth_api.register(request_payload, expected_status=201)
        if not isinstance(response, User):
            raise AssertionError(f"Регистрация вернула {type(response).__name__} вместо User")

        self._registry.track(response.id)
        return CreatedUser(user=response, credentials=credentials, request_payload=request_payload)
