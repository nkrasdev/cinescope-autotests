import time
from collections.abc import Mapping
from typing import Any

import requests

from tests.constants.endpoints import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    CONFIRM_ENDPOINT,
    LOGIN_ENDPOINT,
    LOGOUT_ENDPOINT,
    REFRESH_ENDPOINT,
    REGISTER_ENDPOINT,
)
from tests.models.response_models import ErrorResponse, LoginResponse, LogoutResponse, RefreshedTokens
from tests.models.user_models import User
from tests.request.custom_requester import CustomRequester

type LoginApiResponse = LoginResponse | ErrorResponse
type RegisterApiResponse = User | ErrorResponse
type LogoutApiResponse = LogoutResponse | ErrorResponse
type RefreshTokenApiResponse = RefreshedTokens | ErrorResponse
type ConfirmEmailApiResponse = dict[str, Any] | ErrorResponse


class AuthAPI(CustomRequester):
    _token_issued_at: float | None = None

    def login(
        self,
        email: str | None = ADMIN_EMAIL,
        password: str | None = ADMIN_PASSWORD,
        expected_status: int | None = 200,
    ) -> LoginApiResponse:
        if not email or not password:
            raise ValueError("ADMIN_EMAIL и ADMIN_PASSWORD должны быть указаны в .env file")

        credentials_payload = {"email": email, "password": password}
        response = self.post(LOGIN_ENDPOINT, json=credentials_payload, expected_status=expected_status)
        login_response = self.parse_response(
            response, LoginResponse.model_validate, domain="auth", action="login", email=email
        )
        if isinstance(login_response, LoginResponse):
            self._use_access_token(login_response.access_token)
        return login_response

    def seconds_since_token_issued(self) -> float | None:
        """Age of the access token held by the session, or None when nobody is logged in."""
        if self._token_issued_at is None:
            return None
        return time.monotonic() - self._token_issued_at

    def _use_access_token(self, access_token: str) -> None:
        self.session.headers["Authorization"] = f"Bearer {access_token}"
        self._token_issued_at = time.monotonic()

    def register(self, user_data: Mapping[str, Any], expected_status: int = 201) -> RegisterApiResponse:
        response = self.post(REGISTER_ENDPOINT, json=user_data, expected_status=expected_status)
        return self.parse_response(
            response, User.model_validate, domain="auth", action="register", email=user_data.get("email")
        )

    def logout(self, expected_status: int = 200) -> LogoutApiResponse:
        response = self.get(LOGOUT_ENDPOINT, expected_status=expected_status)
        if response.status_code == requests.codes.ok and response.text.strip() == "OK":
            return LogoutResponse(message=response.text.strip())
        return self.parse_response(response, LogoutResponse.model_validate, domain="auth", action="logout")

    def refresh_token(self, expected_status: int = 200) -> RefreshTokenApiResponse:
        response = self.get(REFRESH_ENDPOINT, expected_status=expected_status)
        refreshed_tokens = self.parse_response(
            response, RefreshedTokens.model_validate, domain="auth", action="refresh"
        )
        if isinstance(refreshed_tokens, RefreshedTokens):
            self._use_access_token(refreshed_tokens.access_token)
        return refreshed_tokens

    def confirm_email(self, token: str, expected_status: int = 200) -> ConfirmEmailApiResponse:
        # The service reads the token from the query string; `/confirm/{token}` is not a route.
        response = self.get(CONFIRM_ENDPOINT, params={"token": token}, expected_status=expected_status)
        return self.parse_response(response, dict[str, Any], domain="auth", action="confirm_email")
