import allure
import pytest
from playwright.sync_api import Page, expect

from tests.models.movie_models import Location
from tests.models.response_models import MoviesPage as MoviesPageResponse
from tests.ui.pages.movies_page import MoviesPage
from tests.utils.data_generator import MovieDataGenerator
from tests.utils.decorators import allure_test_details


@pytest.mark.ui
@allure.epic("Фильмы")
@allure.feature("Каталог фильмов")
class TestMoviesPage:
    @pytest.fixture
    def movies_page(self, page: Page) -> MoviesPage:
        movies_page = MoviesPage(page)
        movies_page.open()
        return movies_page

    @allure_test_details(
        story="Элементы каталога",
        title="В каталоге видны фильмы, фильтры и сортировка",
        description="На первой странице есть карточки фильмов, фильтры «Место» и «Жанр», список «Создано» и навигация по страницам.",
    )
    @pytest.mark.smoke
    def test_catalogue_controls_are_displayed(self, movies_page: MoviesPage):
        with allure.step("Проверить карточки, фильтры, сортировку и номер страницы"):
            movies_page.movies.expect_loaded()
            expect(movies_page.location_filter).to_have_text("Место")
            expect(movies_page.genre_filter).to_have_text("Жанр")
            expect(movies_page.sort_select).to_have_text("Создано")
            expect(movies_page.pagination).to_be_visible()
            expect(movies_page.current_page_link).to_have_text("1")

    @allure_test_details(
        story="Навигация",
        title="Кнопка «Подробнее» в каталоге открывает выбранный фильм",
        description="ID в адресе страницы совпадает с ID фильма на второй карточке.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_movie_card_click_redirects_to_movie_page(self, movies_page: MoviesPage):
        with allure.step("Открыть второй фильм в каталоге"):
            second_movie_id = movies_page.movies.movie_ids()[1]

            movies_page.movies.open_details(movies_page.movies.cards.nth(1))

        with allure.step("Сверить ID фильма в адресе и на карточке"):
            movies_page.expect_path(f"/movies/{second_movie_id}")

    @allure_test_details(
        story="Фильтры каталога",
        title="Фильтр «Место» оставляет в каталоге фильм для {selected}",
        description="До выбора места видны оба новых фильма. После выбора карточка фильма для другого города исчезает.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.parametrize(
        ("selected", "other"), [(Location.MSK, Location.SPB), (Location.SPB, Location.MSK)], ids=["MSK", "SPB"]
    )
    def test_location_filter(self, page: Page, movie_factory, movie_payload, selected, other):
        with allure.step("Опубликовать по одному фильму в каждом городе"):
            other_movie = movie_factory.create(movie_payload.model_copy(update={"location": other, "published": True}))
            selected_movie = movie_factory.create(
                movie_payload.model_copy(
                    update={"location": selected, "published": True, "name": f"{movie_payload.name} {selected}"}
                )
            )

        movies_page = MoviesPage(page)
        movies_page.open()
        with allure.step("Проверить, что до фильтрации видны оба фильма"):
            expect(movies_page.movies.card_by_title(selected_movie.name)).to_be_visible()
            expect(movies_page.movies.card_by_title(other_movie.name)).to_be_visible()

        with allure.step(f"Выбрать {selected} в фильтре «Место»"):
            movies_page.filter_by_location(selected.value)

        with allure.step("Проверить параметр locations и видимость обеих карточек"):
            movies_page.expect_query_parameter("locations", selected.value)
            expect(movies_page.movies.card_by_title(selected_movie.name)).to_be_visible()
            expect(movies_page.movies.card_by_title(other_movie.name)).to_have_count(0)

    @allure_test_details(
        story="Фильтры каталога",
        title="Фильтр «Жанр» оставляет только фильм выбранного жанра",
        description="В адресе страницы указан ID выбранного жанра. В каталоге видна единственная карточка фильма этого жанра.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_genre_filter(self, page: Page, genre_factory, movie_factory, movie_payload):
        with allure.step("Создать жанр и опубликовать в нём один фильм"):
            genre = genre_factory.create(MovieDataGenerator.generate_genre_name())
            movie = movie_factory.create(movie_payload.model_copy(update={"genre_id": genre.id, "published": True}))

        with allure.step("Открыть каталог и выбрать созданный жанр"):
            movies_page = MoviesPage(page)
            movies_page.open()
            movies_page.filter_by_genre(genre.name)

        with allure.step("Проверить параметр genreId и единственную карточку"):
            movies_page.expect_query_parameter("genreId", str(genre.id))
            expect(movies_page.movies.cards).to_have_count(1)
            expect(movies_page.movies.card_by_title(movie.name)).to_be_visible()

    @allure_test_details(
        story="Сортировка",
        title="Сортировка «Старые» выводит сначала самые ранние фильмы",
        description="Порядок карточек меняется и совпадает с ответом API для createdAt=asc.",
    )
    def test_sort_by_oldest(self, movies_page: MoviesPage, api_manager):
        with allure.step("Запомнить порядок фильмов и выбрать «Старые»"):
            newest_first_ids = movies_page.movies.movie_ids()

            movies_page.sort_by(MoviesPage.SORT_OLDEST)

        with allure.step("Проверить параметр createdAt и смену первой карточки"):
            movies_page.expect_query_parameter("createdAt", "asc")
            expect(movies_page.movies.more_buttons.first).not_to_have_attribute(
                "href", f"/movies/{newest_first_ids[0]}"
            )
            oldest_first_ids = movies_page.movies.movie_ids()

        with allure.step("Сравнить порядок карточек с ответом API"):
            api_page = api_manager.movies_api.get_movies(params={"createdAt": "asc", "pageSize": len(oldest_first_ids)})
            assert isinstance(api_page, MoviesPageResponse)
            assert oldest_first_ids == [movie.id for movie in api_page.movies]

    @allure_test_details(
        story="Пагинация",
        title="Ссылка «Вперёд» открывает вторую страницу каталога",
        description="Список фильмов продолжается, номер страницы меняется на 2 и появляется ссылка «Назад».",
    )
    def test_pagination_opens_next_page(self, movies_page: MoviesPage):
        with allure.step("Запомнить фильмы первой страницы и проверить отсутствие ссылки «Назад»"):
            first_page_ids = movies_page.movies.movie_ids()
            expect(movies_page.previous_page_link).to_be_hidden()

        with allure.step("Нажать «Вперёд»"):
            movies_page.go_to_next_page()

        with allure.step("Проверить номер страницы и ссылку «Назад»"):
            movies_page.expect_query_parameter("page", "2")
            expect(movies_page.current_page_link).to_have_text("2")
            expect(movies_page.previous_page_link).to_be_visible()

        with allure.step("Проверить продолжение списка фильмов"):
            expect(movies_page.movies.more_buttons.first).not_to_have_attribute("href", f"/movies/{first_page_ids[0]}")
            # Other runs add and remove the newest movies meanwhile, so pages may shift by a card or two:
            # compare positions in the newest-first order instead of requiring disjoint pages.
            second_page_ids = movies_page.movies.movie_ids()
            assert max(second_page_ids) <= min(first_page_ids), "Вторая страница должна продолжать список после первой"
            assert min(second_page_ids) < min(first_page_ids)

    @allure_test_details(
        story="Пагинация",
        title="При переходе на вторую страницу сохраняется сортировка «Старые»",
        description="После нажатия «Вперёд» в адресе страницы остаётся параметр createdAt=asc и появляется page=2.",
    )
    @pytest.mark.xfail(
        reason="Ссылки пагинации не содержат параметров фильтров: переход на страницу 2 сбрасывает сортировку",
        raises=AssertionError,
        strict=True,
    )
    def test_pagination_keeps_sorting(self, movies_page: MoviesPage):
        with allure.step("Выбрать «Старые» и нажать «Вперёд»"):
            movies_page.sort_by(MoviesPage.SORT_OLDEST)

            movies_page.go_to_next_page()

        with allure.step("Проверить номер страницы и сортировку в адресе"):
            movies_page.expect_query_parameter("page", "2")
            movies_page.expect_query_parameter("createdAt", "asc")
