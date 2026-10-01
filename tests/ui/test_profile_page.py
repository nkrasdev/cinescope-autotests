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
        story="Отображение данных",
        title="Профиль показывает данные текущего пользователя",
        description="Проверка, что в профиле отображаются ФИО, email и роль вошедшего пользователя, а платежей ещё нет.",
        severity=allure.severity_level.NORMAL,
    )
    def test_profile_shows_user_data(self, logged_in_page: Page, registered_user: UserCreate):
        logged_in_page.locator("[data-qa-id='profile_page_button']").click()
        profile_page = ProfilePage(logged_in_page)
        profile_page.expect_path(ProfilePage.path)

        expect(profile_page.full_name).to_have_text(f"ФИО: {registered_user.full_name}")
        expect(profile_page.email).to_have_text(f"Email: {registered_user.email}")
        expect(profile_page.roles).to_have_text("Роли: USER")
        expect(profile_page.no_payments_message).to_be_visible()

    @allure_test_details(
        story="История платежей",
        title="Профиль показывает оплаченный билет",
        description="""
        Шаги:
        1. Оплатить билеты через API от имени пользователя.
        2. Войти этим пользователем и открыть профиль.
        3. Проверить, что в истории платежей есть фильм, количество билетов и сумма.
        """,
        severity=allure.severity_level.NORMAL,
    )
    def test_profile_shows_payment(self, logged_in_page: Page, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        with allure.step("Оплатить билеты через API от имени того же пользователя"):
            payment_payload = {"movieId": created_movie.id, "amount": PAYMENT_TICKETS_AMOUNT, "card": PAYMENT_CARD}
            api_manager.payment_api.create_payment(payment_payload, expected_status=201)

        profile_page = ProfilePage(logged_in_page)
        profile_page.open()

        expect(profile_page.no_payments_message).to_be_hidden()
        payment_row = profile_page.payment_rows.filter(has_text=str(created_movie.id))
        expect(payment_row).to_contain_text(str(PAYMENT_TICKETS_AMOUNT))
        expect(payment_row).to_contain_text(str(created_movie.price * PAYMENT_TICKETS_AMOUNT))

    @allure_test_details(
        story="Доступ",
        title="Гость не видит данных профиля",
        description="Проверка, что страница профиля не показывает пользовательские данные и кнопку выхода без авторизации.",
        severity=allure.severity_level.NORMAL,
    )
    def test_guest_sees_no_profile_data(self, page: Page):
        profile_page = ProfilePage(page)
        page.goto(profile_page.build_url(ProfilePage.path), wait_until="domcontentloaded")

        profile_page.expect_guest_header()
        expect(profile_page.logout_button).to_be_hidden()
        expect(profile_page.email).to_be_hidden()
