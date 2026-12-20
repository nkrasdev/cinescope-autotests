import allure
import pytest
from playwright.sync_api import Page, expect

from tests.constants.payment_data import PAYMENT_CARD, PAYMENT_TICKETS_AMOUNT
from tests.models.movie_models import Movie
from tests.models.request_models import UserCreate
from tests.ui.pages.profile_page import ProfilePage
from tests.utils.decorators import allure_test_details


@pytest.mark.ui
@allure.epic("Пользователи")
@allure.feature("Страница профиля")
class TestProfilePage:
    @allure_test_details(
        story="Данные профиля",
        title="Новый пользователь видит свои данные в профиле",
        description="В профиле указаны ФИО, email и роль USER. История платежей пуста.",
    )
    def test_profile_shows_user_data(self, logged_in_page: Page, registered_user: UserCreate):
        with allure.step("Открыть профиль из шапки сайта"):
            profile_page = ProfilePage(logged_in_page)
            profile_page.header_profile_button.click()
            profile_page.expect_path(ProfilePage.path)

        with allure.step("Сверить данные профиля и проверить отсутствие платежей"):
            expect(profile_page.full_name).to_have_text(f"ФИО: {registered_user.full_name}")
            expect(profile_page.email).to_have_text(f"Email: {registered_user.email}")
            expect(profile_page.roles).to_have_text("Роли: USER")
            expect(profile_page.no_payments_message).to_be_visible()

    @allure_test_details(
        story="История платежей",
        title="Пользователь видит покупку билетов в профиле",
        description="В истории платежей указаны ID фильма, количество билетов и общая сумма покупки.",
    )
    def test_profile_shows_payment(self, logged_in_page: Page, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        with allure.step("Оплатить билеты через API от имени пользователя"):
            payment_payload = {"movieId": created_movie.id, "amount": PAYMENT_TICKETS_AMOUNT, "card": PAYMENT_CARD}
            api_manager.payment_api.create_payment(payment_payload, expected_status=201)

        with allure.step("Открыть профиль после оплаты"):
            profile_page = ProfilePage(logged_in_page)
            profile_page.open()

        with allure.step("Сверить фильм, количество билетов и сумму в истории платежей"):
            expect(profile_page.no_payments_message).to_be_hidden()
            payment_row = profile_page.payment_rows.filter(has_text=str(created_movie.id))
            expect(payment_row).to_contain_text(str(PAYMENT_TICKETS_AMOUNT))
            expect(payment_row).to_contain_text(str(created_movie.price * PAYMENT_TICKETS_AMOUNT))

    @allure_test_details(
        story="Права доступа",
        title="Гость не видит данные профиля",
        description="При прямом переходе на страницу профиля видна кнопка «Войти». Email и кнопка выхода скрыты.",
    )
    def test_guest_sees_no_profile_data(self, page: Page):
        with allure.step("Открыть профиль по прямой ссылке без входа"):
            profile_page = ProfilePage(page)
            page.goto(profile_page.build_url(ProfilePage.path), wait_until="domcontentloaded")

        with allure.step("Проверить шапку сайта и отсутствие данных профиля"):
            profile_page.expect_guest_header()
            expect(profile_page.logout_button).to_be_hidden()
            expect(profile_page.email).to_be_hidden()
