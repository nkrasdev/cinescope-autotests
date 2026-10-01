import re

import allure
import pytest
from playwright.sync_api import Page, expect

from tests.models.movie_models import Movie
from tests.models.response_models import MoviesPage as MoviesPageResponse
from tests.ui.pages.login_page import LoginPage
from tests.ui.pages.main_page import MainPage
from tests.ui.pages.movie_details_page import MovieDetailsPage
from tests.ui.pages.movies_page import MoviesPage
from tests.utils.decorators import allure_test_details


@pytest.mark.ui
@allure.epic("Фильмы")
@allure.feature("Главная страница")
class TestMainPage:
    @pytest.fixture(autouse=True)
    def open_main_page(self, page: Page):
        self.main_page = MainPage(page)
        self.main_page.open()

    @allure_test_details(
        story="Отображение элементов",
        title="Отображение карточек последних фильмов",
        description="""
        Проверка, что на главной странице отображается секция «Последние фильмы» с карточками.
        Шаги:
        1. Проверить заголовок секции.
        2. Убедиться, что у каждой карточки есть название, изображение и кнопка «Подробнее».
        """,
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.smoke
    def test_last_movies_are_displayed(self):
        expect(self.main_page.last_movies_title).to_be_visible()

        cards = self.main_page.movies
        cards.expect_loaded()
        card_count = cards.cards.count()
        assert card_count > 0, "На главной странице не найдены карточки фильмов."
        expect(cards.cards.get_by_role("heading")).to_have_count(card_count)
        expect(cards.cards.get_by_role("img")).to_have_count(card_count)
        assert len(set(cards.movie_ids())) == card_count, "Карточки должны вести на разные фильмы"

    @allure_test_details(
        story="Отображение элементов",
        title="Шапка сайта для гостя",
        description="Проверка, что неавторизованный пользователь видит кнопку «Войти» и не видит «Профиль».",
        severity=allure.severity_level.NORMAL,
    )
    def test_guest_header(self):
        self.main_page.expect_guest_header()

    @allure_test_details(
        story="Отображение элементов",
        title="Секция показывает действительно последние фильмы",
        description="Проверка, что карточки на главной совпадают с самыми новыми опубликованными фильмами из API.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="Главная отдаёт закэшированный список: фильмы не совпадают с последними в API, часть уже удалена",
        strict=True,
    )
    def test_last_movies_match_api(self, api_manager):
        displayed_ids = self.main_page.movies.movie_ids()

        newest_movies = api_manager.movies_api.get_movies(
            params={"createdAt": "desc", "pageSize": len(displayed_ids)}, expected_status=200
        )

        assert isinstance(newest_movies, MoviesPageResponse)
        assert displayed_ids == [movie.id for movie in newest_movies.movies]

    @allure_test_details(
        story="Навигация",
        title="Кнопка 'Подробнее' перенаправляет на страницу фильма",
        description="""
        Проверка, что клик по кнопке 'Подробнее' ведет на страницу именно этого фильма.
        Список на главной закэширован и содержит удалённые фильмы (см. test_last_movies_match_api),
        поэтому для перехода берётся первая карточка, чей фильм ещё существует.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_more_details_button_redirects_to_movie_page(self, page: Page, api_manager):
        with allure.step("Найти карточку существующего фильма"):
            existing_movie = next(
                (
                    movie
                    for movie_id in self.main_page.movies.movie_ids()
                    if isinstance(
                        movie := api_manager.movies_api.get_movie_by_id(movie_id, expected_status=None), Movie
                    )
                ),
                None,
            )
            assert existing_movie is not None, "На главной нет ни одной карточки существующего фильма"

        with allure.step("Кликнуть 'Подробнее' на карточке"):
            card = self.main_page.movies.card_by_title(existing_movie.name).first
            self.main_page.movies.open_details(card)

        with allure.step("Проверить URL и заголовок страницы фильма"):
            self.main_page.expect_path(f"/movies/{existing_movie.id}")
            expect(MovieDetailsPage(page).movie_title).to_have_text(existing_movie.name)

    @allure_test_details(
        story="Навигация",
        title="Переход на страницу 'Все фильмы' из шапки",
        description="Проверка, что ссылка 'Все фильмы' в шапке ведет в каталог.",
        severity=allure.severity_level.NORMAL,
    )
    def test_all_movies_link_redirects_to_movies_page(self, page: Page):
        self.main_page.header_all_movies_link.click()

        self.main_page.expect_path(MoviesPage.path)
        expect(MoviesPage(page).location_filter).to_be_visible()

    @allure_test_details(
        story="Навигация",
        title="Ссылка 'Показать еще' ведет в каталог",
        description="Проверка, что ссылка под секцией последних фильмов открывает полный список.",
        severity=allure.severity_level.NORMAL,
    )
    def test_show_more_link_redirects_to_movies_page(self, page: Page):
        self.main_page.show_more_link.click()

        expect(page).to_have_url(re.compile(r"/movies/?(\?.*)?$"))
        expect(MoviesPage(page).pagination).to_be_visible()

    @allure_test_details(
        story="Навигация",
        title="Кнопка 'Войти' в шапке открывает страницу входа",
        description="Проверка перехода гостя на страницу входа из шапки.",
        severity=allure.severity_level.NORMAL,
    )
    def test_header_login_button_opens_login_page(self, page: Page):
        self.main_page.header_login_button.click()

        self.main_page.expect_path(LoginPage.path)
        expect(LoginPage(page).submit_button).to_be_visible()
