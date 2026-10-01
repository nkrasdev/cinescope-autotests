import logging
import os
import time
from pathlib import Path

import allure
import pytest
import requests
from faker import Faker

from tests.clients.api_manager import ApiManager
from tests.constants.endpoints import BASE_URL
from tests.models.movie_models import Movie
from tests.models.request_models import MovieCreate, UserCreate
from tests.models.response_models import GenreResponse, LoginResponse
from tests.utils.artifacts import capture_failure_screenshot
from tests.utils.catalog_factory import GenreFactory, MovieFactory
from tests.utils.data_generator import MovieDataGenerator, UserDataGenerator
from tests.utils.logging_utils import log_event
from tests.utils.user_factory import AdminUserFactory, CreatedUser, RegisteredUserFactory
from tests.utils.xdist_groups import xdist_group_for_module

LOGGER = logging.getLogger(__name__)

# Access tokens live for 30 minutes; re-login well before that so long runs keep working.
ADMIN_TOKEN_MAX_AGE_SECONDS = 10 * 60
FIXTURE_LOGIN_ATTEMPTS = 3
FIXTURE_LOGIN_RETRY_DELAY_SECONDS = 1.0
HTTP_SERVER_ERROR = 500

_ALLURE_SUB_SUITES = (
    ("auth", "Аутентификация"),
    ("payment", "Платежи"),
    ("movie", "Фильмы"),
    ("main_page", "Главная"),
    ("genre", "Жанры"),
    ("review", "Отзывы"),
    ("user", "Пользователи"),
)


def _infer_allure_sub_suite(path: Path) -> str:
    stem = path.stem.lower()
    for fragment, sub_suite in _ALLURE_SUB_SUITES:
        if fragment in stem:
            return sub_suite
    return stem.replace("test_", "").replace("_", " ").title()


def _test_layer(item: pytest.Item) -> str:
    """Classify a test by the kind of environment it needs: `ui`, `api` or offline `unit`."""
    if item.get_closest_marker("ui"):
        return "ui"
    if "tests/api/" in item.path.as_posix():
        return "api"
    return "unit"


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    # Every xdist worker would otherwise truncate and interleave the same `log_file`.
    worker_id = os.environ.get("PYTEST_XDIST_WORKER")
    logging_plugin = config.pluginmanager.get_plugin("logging-plugin")
    if worker_id and logging_plugin is not None:
        logging_plugin.set_log_path(str(Path("logs") / f"tests-{worker_id}.log"))


def pytest_sessionstart(session: pytest.Session) -> None:
    log_event(LOGGER, "session", "start")


def pytest_runtest_setup(item: pytest.Item) -> None:
    log_event(LOGGER, "test", "start", nodeid=item.nodeid)


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    # Setup/teardown reports are logged only when they are the reason the test did not pass.
    if report.when != "call" and report.passed:
        return

    log_event(
        LOGGER,
        "test",
        "finish",
        nodeid=report.nodeid,
        phase=report.when,
        outcome=report.outcome,
        duration_sec=round(report.duration, 3),
    )


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        layer = _test_layer(item)
        if layer != "ui":
            item.add_marker(getattr(pytest.mark, layer))
        if group := xdist_group_for_module(item.path.stem):
            item.add_marker(pytest.mark.xdist_group(group))


@pytest.fixture(autouse=True)
def allure_layer_labels(request: pytest.FixtureRequest) -> None:
    layer = _test_layer(request.node)
    allure.dynamic.parent_suite("Cinescope")
    allure.dynamic.suite({"api": "API", "ui": "UI"}.get(layer, "Unit"))
    allure.dynamic.sub_suite(_infer_allure_sub_suite(request.node.path))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):
    report = yield

    # Page objects are opened in fixtures, so a failed setup needs a screenshot as much as a failed call.
    page = getattr(item, "funcargs", {}).get("page")
    if report.failed and report.when in {"setup", "call"} and page is not None:
        screenshot_path = capture_failure_screenshot(page, item.nodeid)
        if screenshot_path is not None:
            allure.attach.file(
                str(screenshot_path),
                name=f"screenshot ({report.when})",
                attachment_type=allure.attachment_type.PNG,
            )
    return report


@pytest.fixture(scope="session")
def faker_instance() -> Faker:
    return Faker("ru_RU")


def _new_api_manager(request: pytest.FixtureRequest) -> ApiManager:
    session = requests.Session()
    request.addfinalizer(session.close)
    return ApiManager(session, base_url=BASE_URL)


@pytest.fixture
def api_manager(request: pytest.FixtureRequest) -> ApiManager:
    """Client without a token; `logged_in_user` authorizes this very instance."""
    return _new_api_manager(request)


@pytest.fixture
def guest_api_manager(request: pytest.FixtureRequest) -> ApiManager:
    """Client that stays anonymous even when the test also uses `logged_in_user`."""
    return _new_api_manager(request)


def _login_for_fixture(manager: ApiManager, **credentials: str) -> None:
    """Log a fixture's client in; without credentials the admin from the settings is used.

    The auth service sporadically answers 500 to a valid login. For a shared fixture one such
    response would fail every test of the worker, so server errors are retried here. Tests that
    check login itself call `auth_api.login` directly and still see such a response.
    """
    for attempt in range(1, FIXTURE_LOGIN_ATTEMPTS + 1):
        response = manager.auth_api.login(**credentials, expected_status=None)
        if isinstance(response, LoginResponse):
            return
        if response.status_code < HTTP_SERVER_ERROR or attempt == FIXTURE_LOGIN_ATTEMPTS:
            raise AssertionError(f"Вход для фикстуры не удался: {response.status_code} {response.message_text}")
        time.sleep(FIXTURE_LOGIN_RETRY_DELAY_SECONDS)


def _ensure_fresh_admin_token(manager: ApiManager) -> None:
    token_age = manager.auth_api.seconds_since_token_issued()
    if token_age is None or token_age > ADMIN_TOKEN_MAX_AGE_SECONDS:
        _login_for_fixture(manager)


@pytest.fixture(scope="session")
def admin_session(request: pytest.FixtureRequest) -> ApiManager:
    """One admin HTTP session per pytest worker process."""
    manager = _new_api_manager(request)
    _ensure_fresh_admin_token(manager)
    return manager


@pytest.fixture
def admin_api_manager(admin_session: ApiManager) -> ApiManager:
    """Authenticated admin client; the shared session re-logins before its token expires."""
    _ensure_fresh_admin_token(admin_session)
    return admin_session


@pytest.fixture(scope="session")
def session_genre(admin_session: ApiManager, request: pytest.FixtureRequest) -> GenreResponse:
    """Genre owned by this worker, so movie fixtures do not depend on other users of the shared stand."""
    factory = GenreFactory(admin_session)

    def cleanup() -> None:
        _ensure_fresh_admin_token(admin_session)
        factory.cleanup()

    request.addfinalizer(cleanup)
    return factory.create(MovieDataGenerator.generate_genre_name())


@pytest.fixture()
def user_credentials(faker_instance: Faker) -> tuple[UserCreate, str]:
    return UserDataGenerator.generate_user_payload(faker_instance)


@pytest.fixture()
def movie_payload(session_genre: GenreResponse, faker_instance: Faker) -> MovieCreate:
    return MovieDataGenerator.generate_valid_movie_payload(faker_instance, genre_id=session_genre.id)


@pytest.fixture
def admin_user_factory(
    admin_api_manager: ApiManager,
    faker_instance: Faker,
    request: pytest.FixtureRequest,
) -> AdminUserFactory:
    factory = AdminUserFactory(admin_api_manager, faker_instance)
    request.addfinalizer(factory.cleanup)
    return factory


@pytest.fixture
def registered_user_factory(
    api_manager: ApiManager,
    admin_api_manager: ApiManager,
    faker_instance: Faker,
    request: pytest.FixtureRequest,
) -> RegisteredUserFactory:
    factory = RegisteredUserFactory(api_manager, admin_api_manager, faker_instance)
    request.addfinalizer(factory.cleanup)
    return factory


@pytest.fixture
def movie_factory(
    admin_api_manager: ApiManager,
    request: pytest.FixtureRequest,
) -> MovieFactory:
    factory = MovieFactory(admin_api_manager)
    request.addfinalizer(factory.cleanup)
    return factory


@pytest.fixture
def genre_factory(
    admin_api_manager: ApiManager,
    request: pytest.FixtureRequest,
) -> GenreFactory:
    factory = GenreFactory(admin_api_manager)
    request.addfinalizer(factory.cleanup)
    return factory


@pytest.fixture
def created_movie(movie_factory: MovieFactory, movie_payload: MovieCreate) -> Movie:
    return movie_factory.create(movie_payload.model_copy(update={"published": True}))


@pytest.fixture
def created_movie_unpublished(movie_factory: MovieFactory, movie_payload: MovieCreate) -> Movie:
    return movie_factory.create(movie_payload.model_copy(update={"published": False}))


@pytest.fixture
def registered_account(registered_user_factory: RegisteredUserFactory) -> CreatedUser:
    """The test's own user: registered through the public API and not logged in anywhere yet."""
    return registered_user_factory.create()


@pytest.fixture
def registered_user(registered_account: CreatedUser) -> UserCreate:
    """Credentials of `registered_account`."""
    return registered_account.credentials


@pytest.fixture
def new_registered_user(
    api_manager: ApiManager,
    registered_user: UserCreate,
) -> tuple[ApiManager, UserCreate]:
    return api_manager, registered_user


@pytest.fixture
def logged_in_user(api_manager: ApiManager, registered_account: CreatedUser) -> tuple[ApiManager, str]:
    """API client authorized as `registered_account`, together with that user's id."""
    credentials = registered_account.credentials
    _login_for_fixture(api_manager, email=credentials.email, password=credentials.password)
    return api_manager, registered_account.user.id
