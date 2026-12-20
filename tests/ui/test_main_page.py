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
        story="Последние фильмы",
        title="Главная страница показывает карточки последних фильмов",
        description="У каждой карточки есть название, изображение и ссылка «Подробнее». Ссылки ведут на разные фильмы.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.smoke
    def test_last_movies_are_displayed(self):
        with allure.step("Найти раздел «Последние фильмы» и дождаться карточек"):
            expect(self.main_page.last_movies_title).to_be_visible()

            cards = self.main_page.movies
            cards.expect_loaded()
            card_count = cards.cards.count()

        with allure.step("Проверить названия, изображения и ссылки на разные фильмы"):
            assert card_count > 0, "На главной странице не найдены карточки фильмов."
            expect(cards.cards.get_by_role("heading")).to_have_count(card_count)
            expect(cards.cards.get_by_role("img")).to_have_count(card_count)
            assert len(set(cards.movie_ids())) == card_count, "Карточки должны вести на разные фильмы"

    @allure_test_details(
        story="Шапка сайта",
        title="Гость видит кнопку «Войти» в шапке сайта",
        description="До входа в аккаунт кнопка «Профиль» скрыта.",
    )
    def test_guest_header(self):
        with allure.step("Проверить кнопки «Войти» и «Профиль» в шапке"):
            self.main_page.expect_guest_header()

    @allure_test_details(
        story="Последние фильмы",
        title="На главной странице видны самые новые фильмы из каталога",
        description="ID и порядок карточек совпадают со списком опубликованных фильмов из API при сортировке от новых к старым.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.xfail(
        reason="Главная отдаёт закэшированный список: фильмы не совпадают с последними в API, часть уже удалена",
        raises=AssertionError,
        strict=True,
    )
    def test_last_movies_match_api(self, api_manager):
        with allure.step("Собрать ID фильмов с главной страницы"):
            displayed_ids = self.main_page.movies.movie_ids()

        with allure.step("Запросить последние фильмы через API"):
            newest_movies = api_manager.movies_api.get_movies(
                params={"createdAt": "desc", "pageSize": len(displayed_ids)}, expected_status=200
            )

        with allure.step("Сравнить ID и порядок фильмов"):
            assert isinstance(newest_movies, MoviesPageResponse)
            assert displayed_ids == [movie.id for movie in newest_movies.movies]

    @allure_test_details(
        story="Навигация",
        title="Кнопка «Подробнее» на главной открывает выбранный фильм",
        description="Для доступного в каталоге фильма ID в адресе и заголовок страницы совпадают с данными карточки.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_more_details_button_redirects_to_movie_page(self, page: Page, api_manager):
        with allure.step("Найти карточку фильма, который есть в каталоге"):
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

        with allure.step("Нажать «Подробнее» на карточке"):
            card = self.main_page.movies.card_by_title(existing_movie.name).first
            self.main_page.movies.open_details(card)

        with allure.step("Сверить адрес и заголовок страницы фильма"):
            self.main_page.expect_path(f"/movies/{existing_movie.id}")
            expect(MovieDetailsPage(page).movie_title).to_have_text(existing_movie.name)

    @allure_test_details(
        story="Навигация",
        title="Ссылка «Все фильмы» в шапке открывает каталог",
        description="На странице /movies виден фильтр «Место».",
    )
    def test_all_movies_link_redirects_to_movies_page(self, page: Page):
        with allure.step("Нажать «Все фильмы» в шапке"):
            self.main_page.header_all_movies_link.click()

        with allure.step("Проверить адрес каталога и фильтр «Место»"):
            self.main_page.expect_path(MoviesPage.path)
            expect(MoviesPage(page).location_filter).to_be_visible()

    @allure_test_details(
        story="Навигация",
        title="Ссылка «Показать еще» открывает каталог",
        description="Ссылка под последними фильмами ведёт на страницу /movies с навигацией по страницам.",
    )
    def test_show_more_link_redirects_to_movies_page(self, page: Page):
        with allure.step("Нажать «Показать еще» под карточками"):
            self.main_page.show_more_link.click()

        with allure.step("Проверить адрес каталога и навигацию по страницам"):
            self.main_page.expect_path(MoviesPage.path)
            expect(MoviesPage(page).pagination).to_be_visible()

    @allure_test_details(
        story="Навигация",
        title="Кнопка «Войти» в шапке открывает форму входа",
        description="На странице /login видна кнопка отправки формы.",
    )
    def test_header_login_button_opens_login_page(self, page: Page):
        with allure.step("Нажать «Войти» в шапке"):
            self.main_page.header_login_button.click()

        with allure.step("Проверить адрес и кнопку входа"):
            self.main_page.expect_path(LoginPage.path)
            expect(LoginPage(page).submit_button).to_be_visible()
