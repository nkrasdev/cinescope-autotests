from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from tests.clients.api_manager import ApiManager
from tests.constants.timeouts import EXPECT_TIMEOUT_MS
from tests.models.request_models import UserCreate
from tests.models.user_models import User
from tests.ui.pages.login_page import LoginPage

expect.set_options(timeout=EXPECT_TIMEOUT_MS)


@pytest.fixture
def logged_in_page(page: Page, registered_user: UserCreate) -> Page:
    """Browser page of a freshly registered user who has signed in through the login form."""
    login_page = LoginPage(page)
    login_page.open()
    login_page.login(registered_user.email, registered_user.password)
    login_page.expect_logged_in()
    return page


@pytest.fixture
def delete_user_by_email(admin_api_manager: ApiManager, request: pytest.FixtureRequest) -> Callable[[str], None]:
    """Schedule removal of a user that the test creates through the UI, where its id is not known."""
    emails: list[str] = []

    def cleanup() -> None:
        for email in emails:
            try:
                user = admin_api_manager.users_api.get_user(email, expected_status=None)
            except ValueError:  # the API answers 200 with an empty body when the user does not exist
                continue
            if isinstance(user, User):
                admin_api_manager.users_api.delete_user(user.id, expected_status=None)

    request.addfinalizer(cleanup)
    return emails.append
