from playwright.sync_api import Locator, Page, expect

from tests.ui.pages.base_page import BasePage


class RegisterPage(BasePage):
    path = "/register"
    hydration_marker = "form"

    SUCCESS_TOAST = "Подтвердите свою почту"
    DUPLICATE_EMAIL_TOAST = "Пользователь с таким email уже существует"
    INVALID_EMAIL_ERROR = "Неверная почта"
    SHORT_NAME_ERROR = "Имя должно содержать не менее 2 символов"
    SHORT_PASSWORD_ERROR = "Пароль должен содержать не менее 8 символов"  # nosec B105
    WEAK_PASSWORD_ERROR = "Пароль не соответствует требованиям"  # nosec B105
    PASSWORD_MISMATCH_ERROR = "Введенные пароли не совпадают"  # nosec B105

    def __init__(self, page: Page):
        super().__init__(page)
        self.full_name_input: Locator = self.by_qa("register_full_name_input")
        self.email_input: Locator = self.by_qa("register_email_input")
        self.password_input: Locator = self.by_qa("register_password_input")
        self.password_repeat_input: Locator = self.by_qa("register_password_repeat_input")
        self.submit_button: Locator = self.by_qa("register_submit_button")
        # The header has its own "Войти" link; this one belongs to the form footer and has no test id.
        self.login_link: Locator = page.locator("a[href='/login']:not([data-qa-id])")
        self.field_errors: Locator = page.locator("form p.text-red-500")

    def register(self, *, full_name: str, email: str, password: str, password_repeat: str) -> None:
        self.full_name_input.fill(full_name)
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.password_repeat_input.fill(password_repeat)
        self.submit_button.click()

    def expect_field_error(self, message: str) -> None:
        expect(self.field_errors.filter(has_text=message).first).to_be_visible()

    def expect_no_field_errors(self) -> None:
        expect(self.field_errors).to_have_count(0)
