from uuid import uuid4

import allure
import pytest

from tests.models.response_models import LoginResponse, LogoutResponse, RefreshedTokens
from tests.models.user_models import User
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import UserDataGenerator
from tests.utils.decorators import allure_test_details


@allure.epic("Аутентификация")
@allure.feature("Вход в систему")
class TestAuthentication:
    @allure_test_details(
        story="Вход зарегистрированного пользователя",
        title="Проверка успешного входа зарегистрированного пользователя",
        description="""
        Проверка, что новый, только что зарегистрированный пользователь, может успешно войти в систему.
        Шаги:
        1. Создание нового пользователя через фикстуру.
        2. Попытка входа в систему с учетными данными этого пользователя.
        3. Проверка, что API возвращает токен доступа и корректные данные пользователя.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_registered_user_can_login(self, new_registered_user):
        api_manager, user_payload = new_registered_user

        with allure.step("Попытка входа в систему с учетными данными нового пользователя"):
            response = api_manager.auth_api.login(
                email=user_payload.email, password=user_payload.password, expected_status=200
            )

        with allure.step("Проверка токена и данных пользователя в ответе"):
            login_response = assert_model(response, LoginResponse)
            assert login_response.access_token, "Токен доступа не должен быть пустым"
            assert login_response.expires_in > 0
            assert login_response.user.email == user_payload.email
            assert login_response.user.full_name == user_payload.full_name
            assert login_response.user.roles == ["USER"], "Роль пользователя должна быть 'USER'"
            assert login_response.user.id


@allure.epic("Аутентификация")
@allure.feature("Вход в систему")
class TestLoginErrors:
    @allure_test_details(
        story="Ошибки входа",
        title="Проверка ошибки входа с неверным паролем",
        description="Проверка, что API возвращает 401 при входе с неверным паролем.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_login_wrong_password(self, api_manager, admin_user_factory):
        created_user = admin_user_factory.create()

        with allure.step("Попытка входа с неверным паролем"):
            response = api_manager.auth_api.login(
                email=created_user.credentials.email,
                password=f"Wrong-{uuid4().hex}",
                expected_status=401,
            )
        assert_error_response(response, 401)
        assert "Authorization" not in api_manager.session.headers, "Неуспешный вход не должен выдавать токен"

    @allure_test_details(
        story="Ошибки входа",
        title="Проверка ошибки входа с неизвестным email",
        description="Проверка, что API возвращает 401 при входе с email, которого нет в системе.",
        severity=allure.severity_level.NORMAL,
    )
    def test_login_with_unknown_email(self, api_manager):
        with allure.step("Попытка входа с несуществующим email"):
            response = api_manager.auth_api.login(
                email=UserDataGenerator.generate_random_email(),
                password=f"Synthetic-{uuid4().hex}",
                expected_status=401,
            )
        assert_error_response(response, 401)

    @allure_test_details(
        story="Ошибки входа",
        title="Проверка ошибки входа неподтверждённого пользователя",
        description="Проверка, что API возвращает 403 при входе пользователя с verified=false.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(reason="API позволяет вход с verified=False — флаг не проверяется при логине", strict=True)
    def test_login_unconfirmed_user(self, api_manager, admin_user_factory):
        with allure.step("Создание неподтверждённого пользователя через admin API"):
            created_user = admin_user_factory.create(verified=False)

        with allure.step("Попытка входа неподтверждённого пользователя"):
            response = api_manager.auth_api.login(
                email=created_user.credentials.email,
                password=created_user.credentials.password,
                expected_status=403,
            )
        assert_error_response(response, 403)


@allure.epic("Аутентификация")
@allure.feature("Регистрация")
class TestRegistration:
    @allure_test_details(
        story="Регистрация нового пользователя",
        title="Проверка успешной регистрации пользователя",
        description="Проверка, что API регистрирует нового пользователя и возвращает его данные.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_register_user_success(self, registered_user_factory):
        with allure.step("Отправка запроса на регистрацию нового пользователя"):
            registered_user = registered_user_factory.create()

        assert registered_user.user.email == registered_user.credentials.email
        assert registered_user.user.full_name == registered_user.credentials.full_name
        assert registered_user.user.roles == ["USER"]
        assert not registered_user.user.banned

    @allure_test_details(
        story="Ошибки регистрации",
        title="Проверка ошибки регистрации с пустым телом",
        description="Проверка, что API возвращает 400 при регистрации с пустым телом запроса.",
        severity=allure.severity_level.NORMAL,
    )
    def test_register_bad_request_empty_body(self, api_manager):
        with allure.step("Отправка запроса регистрации с пустым телом"):
            response = api_manager.auth_api.register(user_data={}, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Проверка ошибки регистрации с несовпадающими паролями",
        description="Проверка, что API возвращает 400, если passwordRepeat отличается от password.",
        severity=allure.severity_level.NORMAL,
    )
    def test_register_mismatched_passwords(self, api_manager, user_credentials, faker_instance):
        credentials, _ = user_credentials
        registration_payload = credentials.model_dump(by_alias=True)
        registration_payload["passwordRepeat"] = UserDataGenerator.generate_random_password(faker_instance)

        with allure.step("Регистрация с другим значением passwordRepeat"):
            response = api_manager.auth_api.register(user_data=registration_payload, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Проверка ошибки регистрации с уже существующим email",
        description="Проверка, что API возвращает 409 при регистрации с email, который уже используется.",
        severity=allure.severity_level.NORMAL,
    )
    def test_register_duplicate_email(self, new_registered_user):
        api_manager, user_payload = new_registered_user
        registration_payload = user_payload.model_dump(by_alias=True)
        registration_payload["passwordRepeat"] = user_payload.password

        with allure.step("Повторная регистрация с тем же email"):
            response = api_manager.auth_api.register(user_data=registration_payload, expected_status=409)
        assert_error_response(response, 409)


@allure.epic("Аутентификация")
@allure.feature("Сессия")
class TestSession:
    @allure_test_details(
        story="Текущий пользователь",
        title="Проверка получения текущего пользователя по токену",
        description="Проверка, что GET /user/me возвращает данные пользователя, которому выдан токен.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_current_user(self, logged_in_user):
        api_manager, user_id = logged_in_user

        with allure.step("Запрос данных текущего пользователя"):
            current_user = assert_model(api_manager.users_api.get_current_user(expected_status=200), User)
        assert current_user.id == user_id

    @allure_test_details(
        story="Обновление токена",
        title="Проверка обновления токенов авторизованного пользователя",
        description="Проверка, что refresh выдаёт новый access-токен, с которым API продолжает узнавать пользователя.",
        severity=allure.severity_level.NORMAL,
    )
    def test_refresh_tokens(self, logged_in_user):
        api_manager, user_id = logged_in_user

        with allure.step("Запрос обновления токенов"):
            refreshed_tokens = assert_model(api_manager.auth_api.refresh_token(expected_status=200), RefreshedTokens)
        assert refreshed_tokens.access_token
        assert refreshed_tokens.expires_in > 0

        with allure.step("Запрос текущего пользователя с новым токеном"):
            assert api_manager.session.headers["Authorization"] == f"Bearer {refreshed_tokens.access_token}"
            current_user = assert_model(api_manager.users_api.get_current_user(expected_status=200), User)
        assert current_user.id == user_id

    @allure_test_details(
        story="Выход из аккаунта",
        title="Проверка выхода авторизованного пользователя",
        description="Проверка, что после logout refresh-токен перестаёт действовать.",
        severity=allure.severity_level.NORMAL,
    )
    def test_logout(self, logged_in_user):
        api_manager, _ = logged_in_user

        with allure.step("Запрос logout"):
            logout_response = assert_model(api_manager.auth_api.logout(expected_status=200), LogoutResponse)
        assert logout_response.message

        with allure.step("Попытка обновить токены после выхода"):
            response = api_manager.auth_api.refresh_token(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Подтверждение email",
        title="Проверка подтверждения email с невалидным токеном",
        description="Проверка, что GET /confirm?token=... отклоняет несуществующий токен с ошибкой 400.",
        severity=allure.severity_level.MINOR,
    )
    def test_confirm_email_invalid_token(self, api_manager):
        with allure.step("Запрос подтверждения email с невалидным токеном"):
            response = api_manager.auth_api.confirm_email(
                token="invalid-token",  # nosec B106
                expected_status=400,
            )
        error = assert_error_response(response, 400)
        assert "токен" in error.message_text.lower()

    @allure_test_details(
        story="Обновление токена",
        title="Проверка ошибки обновления токена без авторизации",
        description="Проверка, что refresh-endpoint возвращает 401 без токена авторизации.",
        severity=allure.severity_level.NORMAL,
    )
    def test_refresh_tokens_unauthorized(self, api_manager):
        with allure.step("Запрос обновления токенов без авторизации"):
            response = api_manager.auth_api.refresh_token(expected_status=401)
        assert_error_response(response, 401)
