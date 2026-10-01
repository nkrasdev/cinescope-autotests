from playwright.sync_api import Locator, Page, expect

from tests.ui.pages.base_page import BasePage


class LoginPage(BasePage):
    path = "/login"
    hydration_marker = "form"

    SUCCESS_TOAST = "Вы вошли в аккаунт"
    INVALID_CREDENTIALS_TOAST = "Неверная почта или пароль"
    EMPTY_EMAIL_ERROR = "Поле email не может быть пустым"
    EMPTY_PASSWORD_ERROR = "Поле пароль не может быть пустым"  # nosec B105

    def __init__(self, page: Page):
        super().__init__(page)
        self.email_input: Locator = self.by_qa("login_email_input")
        self.password_input: Locator = self.by_qa("login_password_input")
        self.submit_button: Locator = self.by_qa("login_submit_button")
        self.register_link: Locator = page.get_by_role("link", name="Зарегистрироваться")
        self.field_errors: Locator = page.locator("form p.text-red-500")

    def login(self, email: str, password: str) -> None:
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.submit_button.click()

    def expect_logged_in(self) -> None:
        self.expect_toast(self.SUCCESS_TOAST)
        self.expect_path("/")
        self.expect_authorized_header()

    def expect_field_errors(self, *messages: str) -> None:
        expect(self.field_errors).to_have_text(list(messages))
