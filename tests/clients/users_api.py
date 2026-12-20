from collections.abc import Mapping
from typing import Any

import requests

from tests.constants.endpoints import (
    CURRENT_USER_ENDPOINT,
    USER_BY_ID_ENDPOINT,
    USER_BY_ID_OR_EMAIL_ENDPOINT,
    USERS_ENDPOINT,
)
from tests.models.response_models import ErrorResponse, UsersPage
from tests.models.user_models import UpdatedUser, User
from tests.request.custom_requester import CustomRequester

type UsersPageResponse = UsersPage | ErrorResponse
type UserApiResponse = User | ErrorResponse
type UpdatedUserApiResponse = UpdatedUser | ErrorResponse


class UsersAPI(CustomRequester):
    def create_user(self, user_data: Mapping[str, Any], expected_status: int | None = 201) -> UserApiResponse:
        response = self.post(USERS_ENDPOINT, json=user_data, expected_status=expected_status)
        return self.parse_response(
            response, User.model_validate, domain="user", action="create", email=user_data.get("email")
        )

    def get_current_user(self, expected_status: int | None = 200) -> UserApiResponse:
        response = self.get(CURRENT_USER_ENDPOINT, expected_status=expected_status)
        return self.parse_response(response, User.model_validate, domain="user", action="get_current")

    def get_user(self, id_or_email: str, expected_status: int | None = 200) -> UserApiResponse:
        response = self.get(
            USER_BY_ID_OR_EMAIL_ENDPOINT.format(id_or_email=id_or_email), expected_status=expected_status
        )
        return self.parse_response(response, User.model_validate, domain="user", action="get", id_or_email=id_or_email)

    def get_users(
        self,
        params: Mapping[str, Any] | None = None,
        expected_status: int | None = 200,
    ) -> UsersPageResponse:
        response = self.get(USERS_ENDPOINT, params=params, expected_status=expected_status)
        return self.parse_response(response, UsersPage.model_validate, domain="user", action="list", params=params)

    def edit_user(
        self,
        user_id: str,
        user_data: Mapping[str, Any],
        expected_status: int | None = 200,
    ) -> UpdatedUserApiResponse:
        response = self.patch(
            USER_BY_ID_ENDPOINT.format(user_id=user_id), json=user_data, expected_status=expected_status
        )
        return self.parse_response(response, UpdatedUser.model_validate, domain="user", action="edit", user_id=user_id)

    def delete_user(self, user_id: str, expected_status: int | None = 200) -> UserApiResponse | None:
        response = self.delete(USER_BY_ID_ENDPOINT.format(user_id=user_id), expected_status=expected_status)
        # DEV can return an empty 200. Preserve that distinction for the response contract test.
        if response.status_code == requests.codes.ok and not response.content:
            return None
        return self.parse_response(response, User.model_validate, domain="user", action="delete", user_id=user_id)
