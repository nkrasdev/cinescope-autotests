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
        story="Расчёт суммы",
        title="Страница оплаты показывает выбранный фильм и цену одного билета",
        description="По умолчанию выбран один билет. Название фильма и сумма совпадают с данными каталога.",
    )
    def test_movie_title_and_price_are_displayed(self):
        with allure.step("Сверить название фильма, количество билетов и сумму"):
            expect(self.payment_page.movie_title).to_have_text(self.movie.name)
            expect(self.payment_page.amount_input).to_have_value("1")
            expect(self.payment_page.total).to_have_text(str(self.movie.price))

    @allure_test_details(
        story="Расчёт суммы",
        title="Сумма к оплате меняется при выборе {tickets} билетов",
        description="Сумма к оплате равна цене одного билета, умноженной на выбранное количество.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.parametrize("tickets", [2, PaymentPage.MAX_TICKETS])
    def test_total_depends_on_tickets_amount(self, tickets):
        with allure.step(f"Указать количество билетов — {tickets}"):
            self.payment_page.amount_input.fill(str(tickets))

        with allure.step("Сверить сумму с ценой выбранного количества билетов"):
            expect(self.payment_page.total).to_have_text(str(self.movie.price * tickets))

    @allure_test_details(
        story="Поля карты и количество билетов",
        title="Форма оплаты сообщает о незаполненных данных карты",
        description="После отправки видны ошибки для номера карты и имени владельца. Подтверждение покупки не появляется.",
    )
    def test_payment_form_is_not_submitted_with_empty_fields(self):
        with allure.step("Отправить пустую форму оплаты"):
            self.payment_page.submit_button.click()

        with allure.step("Проверить сообщения для номера карты и имени владельца"):
            self.payment_page.expect_field_error(PaymentPage.CARD_NUMBER_ERROR)
            self.payment_page.expect_field_error(PaymentPage.EMPTY_FIELD_ERROR)
            expect(self.payment_page.success_message).to_be_hidden()

    @allure_test_details(
        story="Поля карты и количество билетов",
        title="Форма оплаты показывает ошибки на русском языке",
        description="В сообщениях для пустых полей карты нет англоязычных подсказок валидатора.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.xfail(
        reason="Для пустых месяца, года и CVC показываются сырые сообщения «Required» и «Expected number, received nan»",
        raises=AssertionError,
        strict=True,
    )
    def test_validation_messages_are_localized(self):
        with allure.step("Отправить пустую форму и дождаться ошибок"):
            self.payment_page.submit_button.click()
            self.payment_page.expect_field_error(PaymentPage.CARD_NUMBER_ERROR)

        with allure.step("Проверить язык сообщений под полями карты"):
            for message in self.payment_page.field_errors.all_inner_texts():
                assert not message.isascii(), f"Сообщение валидации не переведено: {message!r}"

    @allure_test_details(
        story="Поля карты и количество билетов",
        title="Браузер блокирует покупку {tickets} билетов",
        description="Браузер отклоняет количество вне диапазона от 1 до 5. В истории пользователя нет платежей.",
    )
    @pytest.mark.parametrize("tickets", [0, PaymentPage.MAX_TICKETS + 1], ids=["zero", "above-max"])
    def test_tickets_amount_limits(self, logged_in_user, tickets):
        api_manager, _ = logged_in_user
        with allure.step(f"Отправить форму с количеством билетов {tickets}"):
            self.payment_page.amount_input.fill(str(tickets))
            self._fill_card(year=self.payment_page.available_years()[0])

            self.payment_page.submit_button.click()

        with allure.step("Проверить, что браузер отклонил введённое количество"):
            assert not self.payment_page.amount_input.evaluate("input => input.checkValidity()")
            expect(self.payment_page.success_message).to_be_hidden()

        with allure.step("Проверить через API, что история платежей пуста"):
            assert api_manager.payment_api.get_current_user_payments(expected_status=200) == []

    @allure_test_details(
        story="Оплата билетов",
        title="Пользователь видит ошибку при оплате отклонённой картой",
        description="Подтверждение покупки не появляется. В истории пользователя есть платёж за этот фильм со статусом INVALID_CARD.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_payment_with_rejected_card(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Оплатить билет картой с неверным сроком действия"):
            self._fill_card(year=self.payment_page.available_years()[-1])

            self.payment_page.submit_button.click()

        with allure.step("Проверить сообщение об ошибке и отсутствие подтверждения покупки"):
            self.payment_page.expect_toast(PaymentPage.REJECTED_CARD_TOAST)
            expect(self.payment_page.success_message).to_be_hidden()

        with allure.step("Сверить ID фильма и статус платежа через API"):
            payments = api_manager.payment_api.get_current_user_payments(expected_status=200)
            assert isinstance(payments, list)
            assert [
                (payment.movie_id, payment.status) for payment in payments if isinstance(payment, PaymentResponse)
            ] == [(self.movie.id, PaymentStatus.INVALID_CARD)]

    @allure_test_details(
        story="Оплата билетов",
        title="Пользователь видит подтверждение покупки билета",
        description="После оплаты тестовой картой со сроком действия 12/25 на странице видны уведомление и сообщение «Спасибо за покупку».",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="Стенд принимает только карту со сроком 12/25, а форма предлагает годы начиная с текущего",
        raises=AssertionError,
        strict=True,
    )
    def test_successful_payment(self):
        with allure.step("Оплатить билет тестовой картой со сроком действия 12/25"):
            assert APPROVED_YEAR in self.payment_page.available_years(), "В форме нельзя выбрать год одобряемой карты"
            self._fill_card(year=APPROVED_YEAR)

            self.payment_page.submit_button.click()

        with allure.step("Проверить уведомление и подтверждение покупки"):
            self.payment_page.expect_toast(PaymentPage.SUCCESS_TOAST)
            expect(self.payment_page.success_message).to_be_visible()
