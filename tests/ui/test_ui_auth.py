import re

import allure
import pytest
from playwright.sync_api import Page, expect

from tests.models.request_models import UserCreate
from tests.models.user_models import User
from tests.ui.pages.login_page import LoginPage
from tests.ui.pages.main_page import MainPage
from tests.ui.pages.profile_page import ProfilePage
from tests.ui.pages.register_page import RegisterPage
from tests.utils.data_generator import UserDataGenerator
from tests.utils.decorators import allure_test_details

# Any URL that carries form fields means the form was submitted natively instead of through the app.
CREDENTIALS_IN_URL = re.compile(r"[?&](email|password|passwordRepeat|fullName)=")


@allure.epic("Аутентификация")
@allure.feature("Регистрация")
@pytest.mark.ui
class TestUIRegistration:
    @pytest.fixture(autouse=True)
    def open_register_page(self, page: Page):
        self.register_page = RegisterPage(page)
        self.register_page.open()

    @allure_test_details(
        story="Регистрация нового пользователя",
        title="Успешная регистрация пользователя через UI",
        description="""
        Проверка, что пользователь может зарегистрироваться через форму.
        Шаги:
        1. Заполнить форму регистрации валидными данными и отправить её.
        2. Проверить уведомление и переход на страницу входа.
        3. Проверить через API, что пользователь действительно создан с ролью USER.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_registration(self, page: Page, user_credentials, delete_user_by_email, admin_api_manager):
        user, password_repeat = user_credentials
        delete_user_by_email(user.email)

        with allure.step("Заполнить и отправить форму регистрации"):
            self.register_page.register(
                full_name=user.full_name, email=user.email, password=user.password, password_repeat=password_repeat
            )

        with allure.step("Проверить уведомление и переход на страницу входа"):
            self.register_page.expect_toast(RegisterPage.SUCCESS_TOAST)
            self.register_page.expect_path(LoginPage.path)
            expect(page).not_to_have_url(CREDENTIALS_IN_URL)

        with allure.step("Проверить через API, что пользователь создан"):
            created_user = admin_api_manager.users_api.get_user(user.email, expected_status=200)
            assert isinstance(created_user, User)
            assert created_user.full_name == user.full_name
            assert created_user.roles == ["USER"]

    @allure_test_details(
        story="Регистрация с ошибками",
        title="Регистрация с несовпадающими паролями",
        description="Проверка, что форма не отправляется и показывает ошибку, если пароли валидны, но не совпадают.",
        severity=allure.severity_level.NORMAL,
    )
    def test_registration_with_mismatched_passwords(self, user_credentials, faker_instance):
        user, _ = user_credentials
        other_valid_password = UserDataGenerator.generate_random_password(faker_instance)

        self.register_page.register(
            full_name=user.full_name, email=user.email, password=user.password, password_repeat=other_valid_password
        )

        self.register_page.expect_field_error(RegisterPage.PASSWORD_MISMATCH_ERROR)
        self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Регистрация с ошибками",
        title="Валидация пароля при регистрации",
        description="Проверка сообщений формы для слишком короткого пароля и пароля без цифр.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize(
        ("password", "expected_error"),
        [
            ("Ab1", RegisterPage.SHORT_PASSWORD_ERROR),
            ("OnlyLettersPassword", RegisterPage.WEAK_PASSWORD_ERROR),
            ("1234567890", RegisterPage.WEAK_PASSWORD_ERROR),
        ],
        ids=["too-short", "no-digits", "no-letters"],
    )
    def test_registration_password_validation(self, user_credentials, password, expected_error):
        user, _ = user_credentials

        self.register_page.register(
            full_name=user.full_name, email=user.email, password=password, password_repeat=password
        )

        self.register_page.expect_field_error(expected_error)
        self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Регистрация с ошибками",
        title="Регистрация с некорректным email",
        description="Проверка, что форма показывает ошибку для email без домена верхнего уровня.",
        severity=allure.severity_level.NORMAL,
    )
    def test_registration_with_invalid_email(self, user_credentials):
        user, password_repeat = user_credentials
        # Passes the browser's own `type=email` check, so the submit reaches the application validation.
        email_without_top_level_domain = "autotest@localhost"

        self.register_page.register(
            full_name=user.full_name,
            email=email_without_top_level_domain,
            password=user.password,
            password_repeat=password_repeat,
        )

        self.register_page.expect_field_error(RegisterPage.INVALID_EMAIL_ERROR)
        self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Регистрация с ошибками",
        title="Сообщение об ошибке для слишком короткого ФИО",
        description="Проверка, что под полем ФИО показывается ошибка именно про имя.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.xfail(reason="Под полем ФИО выводится ошибка поля email («Неверная почта»)", strict=True)
    def test_registration_with_short_full_name(self, user_credentials, delete_user_by_email):
        user, password_repeat = user_credentials
        delete_user_by_email(user.email)

        self.register_page.register(
            full_name="А", email=user.email, password=user.password, password_repeat=password_repeat
        )

        self.register_page.expect_field_error(RegisterPage.SHORT_NAME_ERROR)

    @allure_test_details(
        story="Регистрация с ошибками",
        title="Регистрация с уже занятым email",
        description="Проверка, что форма сообщает о занятом email и остаётся доступной для исправления.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.xfail(reason="После ответа 409 форма не показывает ошибку и остаётся заблокированной", strict=True)
    def test_registration_with_existing_email(self, registered_user: UserCreate):
        self.register_page.register(
            full_name=registered_user.full_name,
            email=registered_user.email,
            password=registered_user.password,
            password_repeat=registered_user.password,
        )

        self.register_page.expect_toast(RegisterPage.DUPLICATE_EMAIL_TOAST)
        expect(self.register_page.submit_button).to_be_enabled()

    @allure_test_details(
        story="Навигация",
        title="Переход со страницы регистрации на страницу входа",
        description="Проверка ссылки «Войти» под формой регистрации.",
        severity=allure.severity_level.MINOR,
    )
    def test_login_link_opens_login_page(self):
        self.register_page.login_link.click()
        self.register_page.expect_path(LoginPage.path)


@allure.epic("Аутентификация")
@allure.feature("Вход в систему")
@pytest.mark.ui
class TestUILogin:
    @pytest.fixture(autouse=True)
    def open_login_page(self, page: Page):
        self.login_page = LoginPage(page)
        self.login_page.open()

    @allure_test_details(
        story="Вход существующего пользователя",
        title="Успешный вход пользователя через UI",
        description="""
        Проверка, что зарегистрированный пользователь может войти через форму.
        Шаги:
        1. Зарегистрировать пользователя через API (фикстура).
        2. Ввести email и пароль на странице входа.
        3. Проверить уведомление, переход на главную и кнопку профиля в шапке.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.smoke
    def test_user_login(self, page: Page, registered_user: UserCreate):
        with allure.step("Ввести учетные данные и отправить форму"):
            self.login_page.login(registered_user.email, registered_user.password)

        with allure.step("Проверить, что пользователь вошел в систему"):
            self.login_page.expect_logged_in()
            expect(page).not_to_have_url(CREDENTIALS_IN_URL)

    @allure_test_details(
        story="Невалидные учетные данные",
        title="Вход с неверным паролем",
        description="Проверка, что при неверном пароле показывается ошибка и форму можно отправить повторно.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(reason="После ответа 401 форма не показывает ошибку и остаётся заблокированной", strict=True)
    def test_login_with_wrong_password(self, registered_user: UserCreate):
        self.login_page.login(registered_user.email, f"Wrong{registered_user.password}")

        self.login_page.expect_toast(LoginPage.INVALID_CREDENTIALS_TOAST)
        expect(self.login_page.submit_button).to_be_enabled()

    @allure_test_details(
        story="Невалидные учетные данные",
        title="Неверный пароль не авторизует пользователя",
        description="Проверка, что после входа с неверным паролем пользователь остаётся гостем.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_wrong_password_keeps_user_logged_out(self, page: Page, registered_user: UserCreate):
        with page.expect_response(
            lambda response: response.url.endswith("/login") and response.request.method == "POST"
        ):
            self.login_page.login(registered_user.email, f"Wrong{registered_user.password}")

        self.login_page.expect_path(LoginPage.path)
        with allure.step("Открыть главную и убедиться, что пользователь остался гостем"):
            main_page = MainPage(page)
            main_page.open()
            main_page.expect_guest_header()

    @allure_test_details(
        story="Валидация формы",
        title="Отправка пустой формы входа",
        description="Проверка, что пустая форма не отправляется и показывает ошибки под обоими полями.",
        severity=allure.severity_level.NORMAL,
    )
    def test_login_with_empty_fields(self):
        self.login_page.submit_button.click()

        self.login_page.expect_field_errors(LoginPage.EMPTY_EMAIL_ERROR, LoginPage.EMPTY_PASSWORD_ERROR)
        self.login_page.expect_path(LoginPage.path)

    @allure_test_details(
        story="Навигация",
        title="Переход со страницы входа на страницу регистрации",
        description="Проверка ссылки «Зарегистрироваться» под формой входа.",
        severity=allure.severity_level.MINOR,
    )
    def test_register_link_opens_register_page(self):
        self.login_page.register_link.click()
        self.login_page.expect_path(RegisterPage.path)


@allure.epic("Аутентификация")
@allure.feature("Выход из системы")
@pytest.mark.ui
class TestUILogout:
    @allure_test_details(
        story="Выход из аккаунта",
        title="Выход пользователя через страницу профиля",
        description="Проверка, что после выхода пользователь попадает на главную и снова видит кнопку «Войти».",
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_logout(self, logged_in_page: Page):
        profile_page = ProfilePage(logged_in_page)
        profile_page.open()

        profile_page.logout_button.click()

        profile_page.expect_path("/")
        profile_page.expect_guest_header()
