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
# Only the case name is a pytest parameter. Passwords must stay out of Allure parameters.
INVALID_PASSWORDS = {
    "короче восьми символов": ("Ab1", RegisterPage.SHORT_PASSWORD_ERROR),
    "без цифр": ("OnlyLettersPassword", RegisterPage.WEAK_PASSWORD_ERROR),
    "без букв": ("1234567890", RegisterPage.WEAK_PASSWORD_ERROR),
}


@allure.epic("Аутентификация")
@allure.feature("Регистрация")
@pytest.mark.ui
class TestUIRegistration:
    @pytest.fixture(autouse=True)
    def open_register_page(self, page: Page):
        self.register_page = RegisterPage(page)
        self.register_page.open()

    @allure_test_details(
        story="Новая учётная запись",
        title="После регистрации открывается страница входа",
        description="Пользователь видит уведомление о подтверждении почты. API возвращает указанные ФИО и роль USER.",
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

        with allure.step("Сверить ФИО и роль пользователя через API"):
            created_user = admin_api_manager.users_api.get_user(user.email, expected_status=200)
            assert isinstance(created_user, User)
            assert created_user.full_name == user.full_name
            assert created_user.roles == ["USER"]

    @allure_test_details(
        story="Ошибки регистрации",
        title="Форма регистрации отклоняет несовпадающие пароли",
        description="Оба пароля отвечают требованиям. Пользователь видит ошибку и остаётся на странице регистрации.",
    )
    def test_registration_with_mismatched_passwords(self, user_credentials, faker_instance):
        user, _ = user_credentials
        other_valid_password = UserDataGenerator.generate_random_password(faker_instance)

        with allure.step("Отправить форму с разными паролями"):
            self.register_page.register(
                full_name=user.full_name, email=user.email, password=user.password, password_repeat=other_valid_password
            )

        with allure.step("Проверить сообщение о несовпадении паролей и адрес страницы"):
            self.register_page.expect_field_error(RegisterPage.PASSWORD_MISMATCH_ERROR)
            self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Форма регистрации отклоняет пароль {case}",
        description="Пользователь видит причину ошибки и остаётся на странице регистрации.",
    )
    @pytest.mark.parametrize("case", list(INVALID_PASSWORDS), ids=["too-short", "no-digits", "no-letters"])
    def test_registration_password_validation(self, user_credentials, case):
        user, _ = user_credentials
        password, expected_error = INVALID_PASSWORDS[case]

        with allure.step(f"Отправить форму с паролем {case}"):
            self.register_page.register(
                full_name=user.full_name, email=user.email, password=password, password_repeat=password
            )

        with allure.step("Проверить сообщение об ошибке и адрес страницы"):
            self.register_page.expect_field_error(expected_error)
            self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Форма регистрации отклоняет email без домена верхнего уровня",
        description="Пользователь видит ошибку в поле email и остаётся на странице регистрации.",
    )
    def test_registration_with_invalid_email(self, user_credentials):
        user, password_repeat = user_credentials
        # Passes the browser's own `type=email` check, so the submit reaches the application validation.
        email_without_top_level_domain = "autotest@localhost"

        with allure.step("Отправить форму с email без домена верхнего уровня"):
            self.register_page.register(
                full_name=user.full_name,
                email=email_without_top_level_domain,
                password=user.password,
                password_repeat=password_repeat,
            )

        with allure.step("Проверить ошибку в поле email и адрес страницы"):
            self.register_page.expect_field_error(RegisterPage.INVALID_EMAIL_ERROR)
            self.register_page.expect_path(RegisterPage.path)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Форма регистрации сообщает о слишком коротком имени",
        description="Если ввести одну букву, сообщение под полем ФИО указывает минимальную длину имени.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.xfail(
        reason="Под полем ФИО выводится ошибка поля email («Неверная почта»)", raises=AssertionError, strict=True
    )
    def test_registration_with_short_full_name(self, user_credentials, delete_user_by_email):
        user, password_repeat = user_credentials
        delete_user_by_email(user.email)

        with allure.step("Ввести одну букву в поле ФИО и отправить форму"):
            self.register_page.register(
                full_name="А", email=user.email, password=user.password, password_repeat=password_repeat
            )

        with allure.step("Проверить сообщение о минимальной длине имени"):
            self.register_page.expect_field_error(RegisterPage.SHORT_NAME_ERROR)

    @allure_test_details(
        story="Ошибки регистрации",
        title="Форма регистрации сообщает, что email уже занят",
        description="После ошибки пользователь может исправить данные и снова отправить форму.",
    )
    @pytest.mark.xfail(
        reason="После ответа 409 форма не показывает ошибку и остаётся заблокированной",
        raises=AssertionError,
        strict=True,
    )
    def test_registration_with_existing_email(self, registered_user: UserCreate):
        with allure.step("Отправить форму с занятым email"):
            self.register_page.register(
                full_name=registered_user.full_name,
                email=registered_user.email,
                password=registered_user.password,
                password_repeat=registered_user.password,
            )

        with allure.step("Проверить уведомление и доступность кнопки регистрации"):
            self.register_page.expect_toast(RegisterPage.DUPLICATE_EMAIL_TOAST)
            expect(self.register_page.submit_button).to_be_enabled()

    @allure_test_details(
        story="Навигация",
        title="Ссылка «Войти» под формой регистрации открывает страницу входа",
        description="После перехода адрес страницы меняется с /register на /login.",
        severity=allure.severity_level.MINOR,
    )
    def test_login_link_opens_login_page(self):
        with allure.step("Нажать «Войти» под формой регистрации"):
            self.register_page.login_link.click()

        with allure.step("Проверить адрес страницы входа"):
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
        story="Вход по email",
        title="После входа пользователь видит свой профиль в шапке сайта",
        description="Пользователь видит уведомление и попадает на главную страницу. Данные формы не попадают в адрес страницы.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.smoke
    def test_user_login(self, page: Page, registered_user: UserCreate):
        with allure.step("Отправить форму с верными email и паролем"):
            self.login_page.login(registered_user.email, registered_user.password)

        with allure.step("Проверить уведомление, адрес страницы и кнопку профиля"):
            self.login_page.expect_logged_in()
            expect(page).not_to_have_url(CREDENTIALS_IN_URL)

    @allure_test_details(
        story="Ошибки входа",
        title="Форма входа сообщает о неверном пароле",
        description="Пользователь видит сообщение об ошибке и может повторно отправить форму.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="После ответа 401 форма не показывает ошибку и остаётся заблокированной",
        raises=AssertionError,
        strict=True,
    )
    def test_login_with_wrong_password(self, registered_user: UserCreate):
        with allure.step("Войти с неверным паролем"):
            self.login_page.login(registered_user.email, f"Wrong{registered_user.password}")

        with allure.step("Проверить уведомление и доступность кнопки входа"):
            self.login_page.expect_toast(LoginPage.INVALID_CREDENTIALS_TOAST)
            expect(self.login_page.submit_button).to_be_enabled()

    @allure_test_details(
        story="Ошибки входа",
        title="После ввода неверного пароля пользователь остаётся гостем",
        description="Форма входа остаётся открытой. На главной странице по-прежнему видна кнопка «Войти».",
        severity=allure.severity_level.CRITICAL,
    )
    def test_wrong_password_keeps_user_logged_out(self, page: Page, registered_user: UserCreate):
        with allure.step("Войти с неверным паролем и дождаться ответа сервера"):
            with page.expect_response(
                lambda response: response.url.endswith("/login") and response.request.method == "POST"
            ):
                self.login_page.login(registered_user.email, f"Wrong{registered_user.password}")

            self.login_page.expect_path(LoginPage.path)

        with allure.step("Открыть главную страницу и проверить кнопки в шапке"):
            main_page = MainPage(page)
            main_page.open()
            main_page.expect_guest_header()

    @allure_test_details(
        story="Ошибки входа",
        title="Пустая форма входа показывает ошибки в обоих полях",
        description="Под полями email и пароля видны сообщения об ошибках. Пользователь остаётся на странице входа.",
    )
    def test_login_with_empty_fields(self):
        with allure.step("Отправить пустую форму входа"):
            self.login_page.submit_button.click()

        with allure.step("Проверить ошибки в обоих полях и адрес страницы"):
            self.login_page.expect_field_errors(LoginPage.EMPTY_EMAIL_ERROR, LoginPage.EMPTY_PASSWORD_ERROR)
            self.login_page.expect_path(LoginPage.path)

    @allure_test_details(
        story="Навигация",
        title="Ссылка «Зарегистрироваться» под формой входа открывает регистрацию",
        description="После перехода адрес страницы меняется с /login на /register.",
        severity=allure.severity_level.MINOR,
    )
    def test_register_link_opens_register_page(self):
        with allure.step("Нажать «Зарегистрироваться» под формой входа"):
            self.login_page.register_link.click()

        with allure.step("Проверить адрес страницы регистрации"):
            self.login_page.expect_path(RegisterPage.path)


@allure.epic("Аутентификация")
@allure.feature("Выход из системы")
@pytest.mark.ui
class TestUILogout:
    @allure_test_details(
        story="Выход из аккаунта",
        title="После выхода из профиля пользователь возвращается на главную",
        description="В шапке снова видна кнопка «Войти», а кнопка «Профиль» скрыта.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_logout(self, logged_in_page: Page):
        with allure.step("Открыть профиль и выйти из аккаунта"):
            profile_page = ProfilePage(logged_in_page)
            profile_page.open()

            profile_page.logout_button.click()

        with allure.step("Проверить адрес главной страницы и кнопки в шапке"):
            profile_page.expect_path("/")
            profile_page.expect_guest_header()
