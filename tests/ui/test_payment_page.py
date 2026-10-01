import allure
import pytest
from playwright.sync_api import Page, expect

from tests.constants.payment_data import APPROVED_CARD_CVC, APPROVED_CARD_HOLDER, APPROVED_CARD_NUMBER
from tests.models.movie_models import Movie
from tests.models.payment_models import PaymentResponse, PaymentStatus
from tests.ui.pages.payment_page import PaymentPage
from tests.utils.decorators import allure_test_details

# The form sends the expiration date as "MM/YY"; the stand approves only 12/25.
APPROVED_MONTH = "Декабрь"
APPROVED_YEAR = "2025"


@pytest.mark.ui
@allure.epic("Платежи")
@allure.feature("Страница оплаты")
class TestPaymentPage:
    @pytest.fixture(autouse=True)
    def open_payment_page(self, logged_in_page: Page, created_movie: Movie):
        self.movie = created_movie
        self.payment_page = PaymentPage(logged_in_page)
        self.payment_page.open_for_movie(created_movie.id)

    def _fill_card(self, year: str) -> None:
        self.payment_page.fill_card(
            number=APPROVED_CARD_NUMBER,
            holder=APPROVED_CARD_HOLDER,
            month=APPROVED_MONTH,
            year=year,
            cvc=str(APPROVED_CARD_CVC),
        )

    @allure_test_details(
        story="Отображение элементов",
        title="Название фильма и сумма на странице оплаты",
        description="Проверка, что страница оплаты показывает выбранный фильм и его цену за один билет.",
        severity=allure.severity_level.NORMAL,
    )
    def test_movie_title_and_price_are_displayed(self):
        expect(self.payment_page.movie_title).to_have_text(self.movie.name)
        expect(self.payment_page.amount_input).to_have_value("1")
        expect(self.payment_page.total).to_have_text(str(self.movie.price))

    @allure_test_details(
        story="Расчёт суммы",
        title="Сумма к оплате пересчитывается по количеству билетов",
        description="Проверка, что сумма равна цене фильма, умноженной на количество билетов.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.parametrize("tickets", [2, PaymentPage.MAX_TICKETS])
    def test_total_depends_on_tickets_amount(self, tickets):
        self.payment_page.amount_input.fill(str(tickets))

        expect(self.payment_page.total).to_have_text(str(self.movie.price * tickets))

    @allure_test_details(
        story="Валидация формы",
        title="Форма оплаты не отправляется с пустыми полями",
        description="Проверка, что пустая форма показывает ошибки для номера и владельца карты и остаётся на странице.",
        severity=allure.severity_level.NORMAL,
    )
    def test_payment_form_is_not_submitted_with_empty_fields(self):
        self.payment_page.submit_button.click()

        self.payment_page.expect_field_error(PaymentPage.CARD_NUMBER_ERROR)
        self.payment_page.expect_field_error(PaymentPage.EMPTY_FIELD_ERROR)
        expect(self.payment_page.success_message).to_be_hidden()

    @allure_test_details(
        story="Валидация формы",
        title="Сообщения валидации формы оплаты понятны пользователю",
        description="Проверка, что для месяца, года и CVC не выводятся технические сообщения валидатора.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.xfail(
        reason="Для пустых месяца, года и CVC показываются сырые сообщения «Required» и «Expected number, received nan»",
        strict=True,
    )
    def test_validation_messages_are_localized(self):
        self.payment_page.submit_button.click()
        self.payment_page.expect_field_error(PaymentPage.CARD_NUMBER_ERROR)

        for message in self.payment_page.field_errors.all_inner_texts():
            assert not message.isascii(), f"Сообщение валидации не переведено: {message!r}"

    @allure_test_details(
        story="Валидация формы",
        title="Ограничение количества билетов",
        description="""
        Проверка, что количество билетов вне диапазона 1–5 не даёт отправить платёж.
        Поле ограничено атрибутами min/max, поэтому отправку блокирует сам браузер.
        """,
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("tickets", [0, PaymentPage.MAX_TICKETS + 1], ids=["zero", "above-max"])
    def test_tickets_amount_limits(self, logged_in_user, tickets):
        api_manager, _ = logged_in_user
        self.payment_page.amount_input.fill(str(tickets))
        self._fill_card(year=self.payment_page.available_years()[0])

        self.payment_page.submit_button.click()

        assert not self.payment_page.amount_input.evaluate("input => input.checkValidity()")
        expect(self.payment_page.success_message).to_be_hidden()
        with allure.step("Проверить через API, что платёж не создан"):
            assert api_manager.payment_api.get_current_user_payments(expected_status=200) == []

    @allure_test_details(
        story="Сценарии оплаты",
        title="Оплата отклонённой картой",
        description="""
        Шаги:
        1. Заполнить форму картой, которую платёжный сервис отклоняет.
        2. Отправить форму.
        3. Проверить сообщение об ошибке и то, что экран успеха не показан.
        4. Проверить через API, что платёж сохранён со статусом INVALID_CARD.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_payment_with_rejected_card(self, logged_in_user):
        api_manager, _ = logged_in_user
        self._fill_card(year=self.payment_page.available_years()[-1])

        self.payment_page.submit_button.click()

        self.payment_page.expect_toast(PaymentPage.REJECTED_CARD_TOAST)
        expect(self.payment_page.success_message).to_be_hidden()

        with allure.step("Проверить платёж через API"):
            payments = api_manager.payment_api.get_current_user_payments(expected_status=200)
            assert isinstance(payments, list)
            assert [
                (payment.movie_id, payment.status) for payment in payments if isinstance(payment, PaymentResponse)
            ] == [(self.movie.id, PaymentStatus.INVALID_CARD)]

    @allure_test_details(
        story="Сценарии оплаты",
        title="Успешная оплата",
        description="""
        Проверка полного сценария успешной оплаты фильма.
        Шаги:
        1. Заполнить платежную форму данными карты, которую принимает стенд.
        2. Отправить форму.
        3. Проверить сообщение об успешной оплате.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="Стенд принимает только карту со сроком 12/25, а форма предлагает годы начиная с текущего",
        strict=True,
    )
    def test_successful_payment(self):
        assert APPROVED_YEAR in self.payment_page.available_years(), "В форме нельзя выбрать год одобряемой карты"
        self._fill_card(year=APPROVED_YEAR)

        self.payment_page.submit_button.click()

        self.payment_page.expect_toast(PaymentPage.SUCCESS_TOAST)
        expect(self.payment_page.success_message).to_be_visible()
