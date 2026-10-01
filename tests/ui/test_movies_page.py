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
@allure.feature("Страница со списком фильмов")
class TestMoviesPage:
    @pytest.fixture
    def movies_page(self, page: Page) -> MoviesPage:
        movies_page = MoviesPage(page)
        movies_page.open()
        return movies_page

    @allure_test_details(
        story="Отображение элементов",
        title="Отображение каталога, фильтров и сортировки",
        description="Проверка, что каталог показывает карточки фильмов, оба фильтра, сортировку и пагинацию.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.smoke
    def test_catalogue_controls_are_displayed(self, movies_page: MoviesPage):
        movies_page.movies.expect_loaded()
        expect(movies_page.location_filter).to_have_text("Место")
        expect(movies_page.genre_filter).to_have_text("Жанр")
        expect(movies_page.sort_select).to_have_text("Создано")
        expect(movies_page.pagination).to_be_visible()
        expect(movies_page.current_page_link).to_have_text("1")

    @allure_test_details(
        story="Навигация",
        title="Клик по карточке фильма перенаправляет на страницу фильма",
        description="Проверка, что кнопка 'Подробнее' открывает страницу именно выбранного фильма.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_movie_card_click_redirects_to_movie_page(self, movies_page: MoviesPage):
        second_movie_id = movies_page.movies.movie_ids()[1]

        movies_page.movies.open_details(movies_page.movies.cards.nth(1))

        movies_page.expect_path(f"/movies/{second_movie_id}")

    @allure_test_details(
        story="Фильтрация",
        title="Фильтр по месту показывает фильмы только выбранной локации",
        description="""
        Шаги:
        1. Создать через API по одному опубликованному фильму для каждой локации.
        2. Открыть каталог и выбрать локацию в фильтре «Место».
        3. Проверить, что фильм этой локации в списке есть, а фильма другой локации нет.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.parametrize(
        ("selected", "other"), [(Location.MSK, Location.SPB), (Location.SPB, Location.MSK)], ids=["MSK", "SPB"]
    )
    def test_location_filter(self, page: Page, movie_factory, movie_payload, selected, other):
        allure.dynamic.title(f"Фильтр по месту: {selected.value}")
        with allure.step("Подготовка: по одному новому фильму в каждой локации"):
            other_movie = movie_factory.create(movie_payload.model_copy(update={"location": other, "published": True}))
            selected_movie = movie_factory.create(
                movie_payload.model_copy(
                    update={"location": selected, "published": True, "name": f"{movie_payload.name} {selected.value}"}
                )
            )

        movies_page = MoviesPage(page)
        movies_page.open()
        with allure.step("Без фильтра оба новых фильма видны в начале каталога"):
            expect(movies_page.movies.card_by_title(selected_movie.name)).to_be_visible()
            expect(movies_page.movies.card_by_title(other_movie.name)).to_be_visible()

        with allure.step(f"Выбрать место {selected.value}"):
            movies_page.filter_by_location(selected.value)

        with allure.step("В списке остался только фильм выбранной локации"):
            movies_page.expect_query_parameter("locations", selected.value)
            expect(movies_page.movies.card_by_title(selected_movie.name)).to_be_visible()
            expect(movies_page.movies.card_by_title(other_movie.name)).to_have_count(0)

    @allure_test_details(
        story="Фильтрация",
        title="Фильтр по жанру показывает фильмы только выбранного жанра",
        description="""
        Шаги:
        1. Создать через API жанр с единственным опубликованным фильмом.
        2. Выбрать этот жанр в фильтре «Жанр».
        3. Проверить, что в каталоге остался только этот фильм.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_genre_filter(self, page: Page, genre_factory, movie_factory, movie_payload):
        with allure.step("Подготовка: жанр с единственным фильмом"):
            genre = genre_factory.create(MovieDataGenerator.generate_genre_name())
            movie = movie_factory.create(movie_payload.model_copy(update={"genre_id": genre.id, "published": True}))

        movies_page = MoviesPage(page)
        movies_page.open()
        movies_page.filter_by_genre(genre.name)

        movies_page.expect_query_parameter("genreId", str(genre.id))
        expect(movies_page.movies.cards).to_have_count(1)
        expect(movies_page.movies.card_by_title(movie.name)).to_be_visible()

    @allure_test_details(
        story="Сортировка",
        title="Сортировка «Старые» показывает фильмы от самых ранних",
        description="Проверка, что после выбора сортировки порядок карточек совпадает с ответом API для createdAt=asc.",
        severity=allure.severity_level.NORMAL,
    )
    def test_sort_by_oldest(self, movies_page: MoviesPage, api_manager):
        newest_first_ids = movies_page.movies.movie_ids()

        movies_page.sort_by(MoviesPage.SORT_OLDEST)

        movies_page.expect_query_parameter("createdAt", "asc")
        expect(movies_page.movies.more_buttons.first).not_to_have_attribute("href", f"/movies/{newest_first_ids[0]}")
        oldest_first_ids = movies_page.movies.movie_ids()
        api_page = api_manager.movies_api.get_movies(params={"createdAt": "asc", "pageSize": len(oldest_first_ids)})
        assert isinstance(api_page, MoviesPageResponse)
        assert oldest_first_ids == [movie.id for movie in api_page.movies]

    @allure_test_details(
        story="Пагинация",
        title="Переход на следующую страницу каталога",
        description="Проверка, что ссылка «Вперёд» открывает вторую страницу с другими фильмами.",
        severity=allure.severity_level.NORMAL,
    )
    def test_pagination_opens_next_page(self, movies_page: MoviesPage):
        first_page_ids = movies_page.movies.movie_ids()
        expect(movies_page.previous_page_link).to_be_hidden()

        movies_page.go_to_next_page()

        movies_page.expect_query_parameter("page", "2")
        expect(movies_page.current_page_link).to_have_text("2")
        expect(movies_page.previous_page_link).to_be_visible()
        expect(movies_page.movies.more_buttons.first).not_to_have_attribute("href", f"/movies/{first_page_ids[0]}")
        # Other runs add and remove the newest movies meanwhile, so pages may shift by a card or two:
        # compare positions in the newest-first order instead of requiring disjoint pages.
        second_page_ids = movies_page.movies.movie_ids()
        assert max(second_page_ids) <= min(first_page_ids), "Вторая страница должна продолжать список после первой"
        assert min(second_page_ids) < min(first_page_ids)

    @allure_test_details(
        story="Пагинация",
        title="Пагинация сохраняет выбранную сортировку",
        description="Проверка, что при переходе на вторую страницу выбранная сортировка остаётся в URL и в выдаче.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.xfail(
        reason="Ссылки пагинации не содержат параметров фильтров: переход на страницу 2 сбрасывает сортировку",
        strict=True,
    )
    def test_pagination_keeps_sorting(self, movies_page: MoviesPage):
        movies_page.sort_by(MoviesPage.SORT_OLDEST)

        movies_page.go_to_next_page()

        movies_page.expect_query_parameter("page", "2")
        movies_page.expect_query_parameter("createdAt", "asc")
