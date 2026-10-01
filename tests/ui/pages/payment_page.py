from playwright.sync_api import Locator, Page, expect

from tests.ui.pages.base_page import BasePage


class PaymentPage(BasePage):
    hydration_marker = "form"

    MAX_TICKETS = 5
    CARD_NUMBER_ERROR = "Номер карты должен содержать 16 цифр"
    EMPTY_FIELD_ERROR = "Не может быть пустым"
    REJECTED_CARD_TOAST = "Неверные данные карты"
    SUCCESS_TOAST = "Оплата прошла успешно"
    SUCCESS_MESSAGE = "Спасибо за покупку"

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading: Locator = page.get_by_role("heading", name="Покупка билета")
        self.movie_title: Locator = self.heading.locator("xpath=following-sibling::p")
        self.amount_input: Locator = self.by_qa("payment_amount_input")
        self.card_number_input: Locator = self.by_qa("payment_card_number_input")
        self.card_holder_input: Locator = self.by_qa("payment_card_holder_input")
        self.month_select: Locator = self.by_qa("payment_card_month_select")
        self.year_select: Locator = self.by_qa("payment_card_year_select")
        self.cvc_input: Locator = self.by_qa("payment_card_cvc_input")
        self.submit_button: Locator = self.by_qa("payment_submit_button")
        self.total: Locator = page.get_by_text("Сумма к оплате").locator("xpath=following-sibling::p")
        self.field_errors: Locator = page.locator("form p.text-red-500")
        self.success_message: Locator = page.get_by_text(self.SUCCESS_MESSAGE)

    def open_for_movie(self, movie_id: int) -> None:
        self.open_path(f"/payment?movieId={movie_id}")

    def _choose(self, select: Locator, option: str) -> None:
        select.click()
        self.page.get_by_role("option", name=option, exact=True).click()

    def available_years(self) -> list[str]:
        self.year_select.click()
        years = self.page.get_by_role("option").all_inner_texts()
        self.page.keyboard.press("Escape")
        return years

    def fill_card(self, *, number: str, holder: str, month: str, year: str, cvc: str) -> None:
        self.card_number_input.fill(number)
        self.card_holder_input.fill(holder)
        self._choose(self.month_select, month)
        self._choose(self.year_select, year)
        self.cvc_input.fill(cvc)

    def expect_field_error(self, message: str) -> None:
        expect(self.field_errors.filter(has_text=message).first).to_be_visible()
