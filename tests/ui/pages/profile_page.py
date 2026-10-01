from playwright.sync_api import Locator, Page

from tests.ui.pages.base_page import BasePage


class ProfilePage(BasePage):
    path = "/profile"
    hydration_marker = "[data-qa-id='logout_button']"

    NO_PAYMENTS_MESSAGE = "Вы еще не оплатили ни один билет"

    def __init__(self, page: Page):
        super().__init__(page)
        self.logout_button: Locator = self.by_qa("logout_button")
        self.user_id: Locator = page.get_by_text("ID:")
        self.full_name: Locator = page.get_by_text("ФИО:")
        self.email: Locator = page.get_by_text("Email:")
        self.roles: Locator = page.get_by_text("Роли:")
        self.no_payments_message: Locator = page.get_by_text(self.NO_PAYMENTS_MESSAGE)
        self.payment_rows: Locator = page.get_by_role("row")
