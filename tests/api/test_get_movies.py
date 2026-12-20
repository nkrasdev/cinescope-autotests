import allure
import pytest

from tests.models.movie_models import Location
from tests.models.response_models import MoviesPage
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import MovieDataGenerator
from tests.utils.decorators import allure_test_details

# Newest-first page that is large enough to contain a movie created a moment ago by the test itself.
NEWEST_MOVIES = {"createdAt": "desc", "pageSize": 20}


@allure.epic("Фильмы")
@allure.feature("Получение списка фильмов")
class TestGetMovies:
    @allure_test_details(
        story="Пагинация",
        title="По умолчанию API возвращает первые 10 фильмов",
        description="Номер первой страницы равен 1. Число страниц соответствует общему числу фильмов и размеру страницы.",
    )
    @pytest.mark.smoke
    def test_get_movies_default(self, api_manager):
        with allure.step("Запросить фильмы без параметров"):
            response = api_manager.movies_api.get_movies()

        with allure.step("Проверить номер и размер страницы, число фильмов и страниц"):
            movies_page = assert_model(response, MoviesPage)
            assert movies_page.page == 1
            assert movies_page.page_size == 10
            assert len(movies_page.movies) == 10, "На стенде больше 10 фильмов — первая страница должна быть полной"
            assert movies_page.count > 10
            assert movies_page.page_count == -(-movies_page.count // movies_page.page_size)

    @allure_test_details(
        story="Пагинация",
        title="Вторая страница каталога содержит следующие пять фильмов",
        description="При pageSize=5 фильмы с первой страницы не повторяются на второй.",
    )
    def test_get_movies_with_pagination(self, api_manager):
        page_size = 5
        params = {"page": 2, "pageSize": page_size}
        with allure.step("Запросить вторую страницу из пяти фильмов"):
            response = api_manager.movies_api.get_movies(params=params)

        with allure.step("Сверить номер и размер страницы"):
            second_page = assert_model(response, MoviesPage)
            assert len(second_page.movies) == page_size
            assert second_page.page == 2
            assert second_page.page_size == page_size

        with allure.step("Сравнить ID фильмов на первой и второй страницах"):
            first_page = assert_model(
                api_manager.movies_api.get_movies(params={"page": 1, "pageSize": page_size}), MoviesPage
            )
            assert first_page.page == 1
            assert len(first_page.movies) == page_size
            assert not {movie.id for movie in first_page.movies} & {movie.id for movie in second_page.movies}

    @allure_test_details(
        story="Фильтры каталога",
        title="API возвращает фильмы с ценой от 100 до 300 рублей включительно",
        description="В выборку попадают фильмы на обеих границах диапазона. Фильмы дешевле 100 и дороже 300 рублей в неё не входят.",
    )
    def test_get_movies_price_filter(self, api_manager, movie_factory, movie_payload):
        with allure.step("Опубликовать фильмы с ценами 99, 100, 300 и 301 рубль"):
            movies = {
                price: movie_factory.create(
                    movie_payload.model_copy(
                        update={"name": f"{movie_payload.name} {price}", "price": price, "published": True}
                    )
                )
                for price in (99, 100, 300, 301)
            }
        params = {"minPrice": 100, "maxPrice": 300, **NEWEST_MOVIES}
        with allure.step("Запросить фильмы с ценой от 100 до 300 рублей"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверить обе границы диапазона и цены всех фильмов"):
            returned_ids = {movie.id for movie in movies_page.movies}
            assert {price for price, movie in movies.items() if movie.id in returned_ids} == {100, 300}
            for movie in movies_page.movies:
                assert 100 <= movie.price <= 300, (
                    f"Цена фильма {movie.name} ({movie.price}) выходит за диапазон 100-300"
                )

    @allure_test_details(
        story="Фильтры каталога",
        title="API возвращает только фильмы для места показа {location}",
        description="В списке есть новый фильм для выбранного места. У всех фильмов совпадает значение location.",
    )
    @pytest.mark.parametrize("location", list(Location), ids=lambda location: location.value)
    def test_get_movies_location_filter(self, api_manager, movie_factory, movie_payload, location):
        with allure.step(f"Опубликовать фильм для места показа {location}"):
            created_movie = movie_factory.create(
                movie_payload.model_copy(update={"location": location, "published": True})
            )

        params = {"locations": [location.value], **NEWEST_MOVIES}
        with allure.step(f"Запросить фильмы для {location}"):
            movies_page = assert_model(api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step("Проверить ID нового фильма и место показа каждого фильма"):
            assert created_movie.id in {movie.id for movie in movies_page.movies}
            assert {movie.location for movie in movies_page.movies} == {location}

    @allure_test_details(
        story="Фильтры каталога",
        title="API возвращает только фильмы выбранного жанра",
        description="В новом жанре опубликован один фильм. В ответе есть только его ID, а общее число фильмов равно 1.",
    )
    def test_get_movies_genre_filter(self, api_manager, genre_factory, movie_factory, movie_payload):
        with allure.step("Создать жанр и опубликовать в нём один фильм"):
            genre = genre_factory.create(MovieDataGenerator.generate_genre_name())
            genre_movie = movie_factory.create(
                movie_payload.model_copy(update={"genre_id": genre.id, "published": True})
            )

        params = {"genreId": genre.id}
        with allure.step("Запросить фильмы по ID жанра"):
            movies_page = assert_model(api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step("Сверить ID фильма и число результатов"):
            assert [movie.id for movie in movies_page.movies] == [genre_movie.id]
            assert movies_page.count == 1

    @allure_test_details(
        story="Сортировка",
        title="API выводит сначала новые фильмы",
        description="При createdAt=desc даты создания идут от поздних к ранним.",
    )
    def test_get_movies_sort_created_at(self, api_manager):
        params = {"createdAt": "desc"}
        with allure.step("Запросить фильмы с параметром createdAt=desc"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверить порядок дат по убыванию"):
            dates = [movie.created_at for movie in movies_page.movies]
            assert len(set(dates)) > 1, "Для проверки сортировки нужны разные даты создания"
            assert dates == sorted(dates, reverse=True), "Фильмы не отсортированы по убыванию даты"

    @allure_test_details(
        story="Сортировка",
        title="API выводит сначала старые фильмы",
        description="При createdAt=asc даты создания идут от ранних к поздним.",
    )
    def test_get_movies_sort_created_at_asc(self, api_manager):
        params = {"createdAt": "asc"}
        with allure.step("Запросить фильмы с параметром createdAt=asc"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверить порядок дат по возрастанию"):
            dates = [movie.created_at for movie in movies_page.movies]
            assert len(set(dates)) > 1, "Для проверки сортировки нужны разные даты создания"
            assert dates == sorted(dates), "Фильмы не отсортированы по возрастанию даты"

    @allure_test_details(
        story="Публикация",
        title="По умолчанию API возвращает только опубликованные фильмы",
        description="Если опустить параметр published, у каждого фильма в списке published=true.",
    )
    def test_get_movies_published_default(self, api_manager):
        with allure.step("Запросить фильмы без параметра published"):
            response = api_manager.movies_api.get_movies()
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверить статус публикации каждого фильма"):
            assert movies_page.movies
            assert all(movie.published for movie in movies_page.movies)

    @allure_test_details(
        story="Публикация",
        title="Администратор получает только неопубликованные фильмы",
        description="Список с фильтром published=false содержит новый черновик и не содержит опубликованных фильмов.",
    )
    def test_get_movies_unpublished(self, admin_api_manager, created_movie_unpublished):
        params = {"published": False, **NEWEST_MOVIES}
        with allure.step("Запросить неопубликованные фильмы"):
            movies_page = assert_model(admin_api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step("Найти новый черновик и проверить статус публикации каждого фильма"):
            assert created_movie_unpublished.id in {movie.id for movie in movies_page.movies}
            assert not any(movie.published for movie in movies_page.movies)

    @allure_test_details(
        story="Параметры запроса",
        title="API отклоняет запрос фильмов с pageSize={page_size}",
        description="API возвращает 400 и указывает параметр pageSize в сообщении об ошибке.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("page_size", ["abc", 0, 21])
    def test_invalid_page_size(self, api_manager, page_size):
        with allure.step(f"Запросить фильмы с pageSize={page_size}"):
            response = api_manager.movies_api.get_movies(params={"pageSize": page_size}, expected_status=400)

        with allure.step("Проверить код 400 и упоминание pageSize"):
            assert "pageSize" in assert_error_response(response, 400).message_text

    @allure_test_details(
        story="Параметры запроса",
        title="API отклоняет запрос фильмов с неизвестным местом показа",
        description="Если передать NY в параметре locations, API возвращает 400.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_location(self, api_manager):
        params = {"locations": ["NY"]}
        with allure.step("Запросить фильмы для NY"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Параметры запроса",
        title="API отклоняет неизвестный порядок сортировки фильмов",
        description="Если передать random в параметре createdAt, API возвращает 400.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_created_at_enum(self, api_manager):
        params = {"createdAt": "random"}
        with allure.step("Запросить фильмы с параметром createdAt=random"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Параметры запроса",
        title="API отклоняет запрос фильмов с genreId=0",
        description="API возвращает 400 и указывает параметр genreId в сообщении об ошибке.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_genre_id(self, api_manager):
        params = {"genreId": 0}
        with allure.step("Запросить фильмы с параметром genreId=0"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)

        with allure.step("Проверить код 400 и упоминание genreId"):
            assert "genreId" in assert_error_response(response, 400).message_text
