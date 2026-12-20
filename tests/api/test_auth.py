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
        story="Вход по email",
        title="Зарегистрированный пользователь получает токен доступа",
        description="В ответе есть срок действия токена, ID пользователя, его email, ФИО и роль USER.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_registered_user_can_login(self, api_manager, registered_account):
        user_payload = registered_account.credentials

        with allure.step("Войти с данными зарегистрированного пользователя"):
            response = api_manager.auth_api.login(
                email=user_payload.email, password=user_payload.password, expected_status=200
            )

        with allure.step("Сверить токен и данные пользователя"):
            login_response = assert_model(response, LoginResponse)
            assert login_response.access_token, "Токен доступа не должен быть пустым"
            assert login_response.expires_in > 0
            assert login_response.user.email == user_payload.email
            assert login_response.user.full_name == user_payload.full_name
            assert login_response.user.roles == ["USER"], "Роль пользователя должна быть 'USER'"
            assert login_response.user.id == registered_account.user.id


@allure.epic("Аутентификация")
@allure.feature("Вход в систему")
class TestLoginErrors:
    @allure_test_details(
        story="Ошибки входа",
        title="API отклоняет вход с неверным паролем",
        description="API возвращает 401. В сессии не появляется заголовок Authorization.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_login_wrong_password(self, api_manager, admin_user_factory):
        created_user = admin_user_factory.create()

        with allure.step("Войти с верным email и неверным паролем"):
            response = api_manager.auth_api.login(
                email=created_user.credentials.email,
                password=f"Wrong-{uuid4().hex}",
                expected_status=401,
            )
        assert_error_response(response, 401)
        assert "Authorization" not in api_manager.session.headers, "Неуспешный вход не должен выдавать токен"

    @allure_test_details(
        story="Ошибки входа",
        title="API отклоняет вход с неизвестным email",
        description="Если учётной записи с таким email нет, API возвращает 401.",
    )
    def test_login_with_unknown_email(self, api_manager):
        with allure.step("Войти с незарегистрированным email"):
            response = api_manager.auth_api.login(
                email=UserDataGenerator.generate_random_email(),
                password=f"Synthetic-{uuid4().hex}",
                expected_status=401,
            )
        assert_error_response(response, 401)

    @allure_test_details(
        story="Ошибки входа",
        title="Пользователь с неподтверждённым email не может войти",
        description="При verified=false API возвращает 403 даже с верным паролем.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="API позволяет вход с verified=False — флаг не проверяется при логине",
        raises=AssertionError,
        strict=True,
    )
    def test_login_unconfirmed_user(self, api_manager, admin_user_factory):
        with allure.step("Создать пользователя с неподтверждённым email"):
            created_user = admin_user_factory.create(verified=False)

        with allure.step("Войти с верным паролем"):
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
        story="Новая учётная запись",
        title="Новый пользователь получает роль USER",
        description="API возвращает 201, сохраняет указанные email и ФИО и создаёт учётную запись без блокировки.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_register_user_success(self, registered_user_factory):
        with allure.step("Зарегистрировать пользователя"):
            registered_user = registered_user_factory.create()

        with allure.step("Сверить ФИО, email, роль и состояние учётной записи"):
            assert registered_user.user.email == registered_user.credentials.email
            assert registered_user.user.full_name == registered_user.credentials.full_name
            assert registered_user.user.roles == ["USER"]
            assert not registered_user.user.banned

    @allure_test_details(
        story="Ошибки регистрации",
        title="API отклоняет регистрацию без данных",
        description="Если отправить пустой объект JSON, API возвращает 400.",
    )
    def test_register_bad_request_empty_body(self, api_manager):
        with allure.step("Отправить пустой объект вместо данных пользователя"):
            response = api_manager.auth_api.register(user_data={}, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Ошибки регистрации",
        title="API отклоняет регистрацию с разными паролями",
        description="Если значения password и passwordRepeat различаются, API возвращает 400.",
    )
    def test_register_mismatched_passwords(self, api_manager, user_credentials, faker_instance):
        credentials, _ = user_credentials
        registration_payload = credentials.model_dump(by_alias=True)
        registration_payload["passwordRepeat"] = UserDataGenerator.generate_random_password(faker_instance)

        with allure.step("Указать разные пароли при регистрации"):
            response = api_manager.auth_api.register(user_data=registration_payload, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Ошибки регистрации",
        title="API отклоняет повторную регистрацию с тем же email",
        description="Если email уже занят, API возвращает 409.",
    )
    def test_register_duplicate_email(self, api_manager, registered_account):
        with allure.step("Повторить регистрацию с тем же email"):
            response = api_manager.auth_api.register(user_data=registered_account.request_payload, expected_status=409)
        assert_error_response(response, 409)


@allure.epic("Аутентификация")
@allure.feature("Сессия")
class TestSession:
    @allure_test_details(
        story="Текущий пользователь",
        title="API возвращает профиль владельца токена",
        description="ID в ответе GET /user/me совпадает с ID пользователя, который вошёл в систему.",
    )
    def test_get_current_user(self, logged_in_user):
        api_manager, user_id = logged_in_user

        with allure.step("Запросить профиль с токеном пользователя"):
            current_user = assert_model(api_manager.users_api.get_current_user(expected_status=200), User)
        assert current_user.id == user_id

    @allure_test_details(
        story="Обновление токена",
        title="После обновления токена пользователь сохраняет доступ к профилю",
        description="Клиент подставляет полученный токен в Authorization. Запрос профиля возвращает прежний ID.",
    )
    def test_refresh_tokens(self, logged_in_user):
        api_manager, user_id = logged_in_user

        with allure.step("Обновить токен доступа"):
            refreshed_tokens = assert_model(api_manager.auth_api.refresh_token(expected_status=200), RefreshedTokens)
        assert refreshed_tokens.access_token
        assert refreshed_tokens.expires_in > 0

        with allure.step("Запросить профиль с обновлённым токеном"):
            assert api_manager.session.headers["Authorization"] == f"Bearer {refreshed_tokens.access_token}"
            current_user = assert_model(api_manager.users_api.get_current_user(expected_status=200), User)
        assert current_user.id == user_id

    @allure_test_details(
        story="Выход из аккаунта",
        title="После выхода пользователь не может обновить токен",
        description="Запрос на выход возвращает 200 и сообщение. Следующая попытка обновить токен возвращает 401.",
    )
    def test_logout(self, logged_in_user):
        api_manager, _ = logged_in_user

        with allure.step("Выйти из аккаунта"):
            logout_response = assert_model(api_manager.auth_api.logout(expected_status=200), LogoutResponse)
        assert logout_response.message

        with allure.step("Запросить новый токен после выхода"):
            response = api_manager.auth_api.refresh_token(expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Подтверждение email",
        title="API отклоняет неверный токен подтверждения email",
        description="API возвращает 400 и указывает на ошибку в токене.",
        severity=allure.severity_level.MINOR,
    )
    def test_confirm_email_invalid_token(self, api_manager):
        with allure.step("Подтвердить email с неверным токеном"):
            response = api_manager.auth_api.confirm_email(
                token="invalid-token",  # nosec B106
                expected_status=400,
            )
        error = assert_error_response(response, 400)
        assert "токен" in error.message_text.lower()

    @allure_test_details(
        story="Обновление токена",
        title="Гость не может обновить токен",
        description="Запрос GET /refresh-tokens без авторизации возвращает 401.",
    )
    def test_refresh_tokens_unauthorized(self, api_manager):
        with allure.step("Запросить новый токен без авторизации"):
            response = api_manager.auth_api.refresh_token(expected_status=401)
        assert_error_response(response, 401)
