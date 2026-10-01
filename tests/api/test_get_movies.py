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
        title="Проверка получения фильмов с пагинацией по умолчанию",
        description="Проверка, что при запросе без параметров API возвращает первую страницу с 10 фильмами.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.smoke
    def test_get_movies_default(self, api_manager):
        with allure.step("Отправка GET-запроса без параметров"):
            response = api_manager.movies_api.get_movies()
        with allure.step(
            "Проверка, что ответ содержит список фильмов и корректные параметры пагинации по умолчанию (page=1, pageSize=10)"
        ):
            movies_page = assert_model(response, MoviesPage)
            assert movies_page.page == 1
            assert movies_page.page_size == 10
            assert len(movies_page.movies) == 10, "На стенде больше 10 фильмов — первая страница должна быть полной"
            assert movies_page.count > 10
            assert movies_page.page_count == -(-movies_page.count // movies_page.page_size)

    @allure_test_details(
        story="Пагинация",
        title="Проверка получения фильмов с кастомными параметрами пагинации",
        description="Проверка, что API корректно обрабатывает параметры пагинации `page` и `pageSize`.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_with_pagination(self, api_manager):
        page_size = 5
        params = {"page": 2, "pageSize": page_size}
        with allure.step(f"Отправка GET-запроса с кастомной пагинацией: {params}"):
            response = api_manager.movies_api.get_movies(params=params)

        with allure.step("Проверка, что ответ содержит список фильмов и соответствует заданным параметрам пагинации"):
            second_page = assert_model(response, MoviesPage)
            assert len(second_page.movies) == page_size
            assert second_page.page == 2
            assert second_page.page_size == page_size

        with allure.step("Проверка, что вторая страница не повторяет первую"):
            first_page = assert_model(
                api_manager.movies_api.get_movies(params={"page": 1, "pageSize": page_size}), MoviesPage
            )
            assert not {movie.id for movie in first_page.movies} & {movie.id for movie in second_page.movies}

    @allure_test_details(
        story="Фильтрация",
        title="Проверка фильтрации фильмов по диапазону цен",
        description="Проверка, что фильтры `minPrice` и `maxPrice` работают корректно.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_price_filter(self, api_manager):
        params = {"minPrice": 100, "maxPrice": 300}
        with allure.step(f"Отправка GET-запроса с фильтром по цене: {params}"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверка, что цены всех полученных фильмов находятся в заданном диапазоне"):
            assert movies_page.movies, "На стенде должны быть фильмы в диапазоне цен 100-300"
            for movie in movies_page.movies:
                assert 100 <= movie.price <= 300, (
                    f"Цена фильма {movie.name} ({movie.price}) выходит за диапазон 100-300"
                )

    @allure_test_details(
        story="Фильтрация",
        title="Проверка фильтрации фильмов по локации",
        description="Проверка, что фильтр по `locations` работает корректно.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("location", list(Location), ids=lambda location: location.value)
    def test_get_movies_location_filter(self, api_manager, movie_factory, movie_payload, location):
        allure.dynamic.title(f"Проверка фильтрации фильмов по локации: {location.value}")
        with allure.step(f"Подготовка: создание опубликованного фильма с локацией '{location.value}'"):
            created_movie = movie_factory.create(
                movie_payload.model_copy(update={"location": location, "published": True})
            )

        params = {"locations": [location.value], **NEWEST_MOVIES}
        with allure.step(f"Отправка GET-запроса с фильтром по локации: {params}"):
            movies_page = assert_model(api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step(f"Проверка, что созданный фильм найден и все фильмы имеют локацию '{location.value}'"):
            assert created_movie.id in {movie.id for movie in movies_page.movies}
            assert {movie.location for movie in movies_page.movies} == {location}

    @allure_test_details(
        story="Фильтрация",
        title="Проверка фильтрации фильмов по жанру",
        description="Проверка, что фильтр по `genreId` возвращает только фильмы выбранного жанра.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_genre_filter(self, api_manager, genre_factory, movie_factory, movie_payload):
        with allure.step("Подготовка: отдельный жанр с единственным опубликованным фильмом"):
            genre = genre_factory.create(MovieDataGenerator.generate_genre_name())
            genre_movie = movie_factory.create(
                movie_payload.model_copy(update={"genre_id": genre.id, "published": True})
            )

        params = {"genreId": genre.id}
        with allure.step(f"Отправка GET-запроса с фильтром по жанру: {params}"):
            movies_page = assert_model(api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step("Проверка, что найден только фильм выбранного жанра"):
            assert [movie.id for movie in movies_page.movies] == [genre_movie.id]
            assert movies_page.count == 1

    @allure_test_details(
        story="Сортировка",
        title="Проверка сортировки фильмов по дате создания",
        description="Проверка, что сортировка `createdAt: desc` работает корректно.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_sort_created_at(self, api_manager):
        params = {"createdAt": "desc"}
        with allure.step(f"Отправка GET-запроса с сортировкой по дате: {params}"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверка, что фильмы отсортированы по дате создания в порядке убывания"):
            dates = [movie.created_at for movie in movies_page.movies]
            assert len(dates) > 1
            assert dates == sorted(dates, reverse=True), "Фильмы не отсортированы по убыванию даты"

    @allure_test_details(
        story="Сортировка",
        title="Проверка сортировки фильмов по дате создания по возрастанию",
        description="Проверка, что сортировка `createdAt: asc` работает корректно.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_sort_created_at_asc(self, api_manager):
        params = {"createdAt": "asc"}
        with allure.step(f"Отправка GET-запроса с сортировкой по дате: {params}"):
            response = api_manager.movies_api.get_movies(params=params)
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверка, что фильмы отсортированы по дате создания в порядке возрастания"):
            dates = [movie.created_at for movie in movies_page.movies]
            assert len(dates) > 1
            assert dates == sorted(dates), "Фильмы не отсортированы по возрастанию даты"

    @allure_test_details(
        story="Фильтрация",
        title="Проверка получения опубликованных фильмов по умолчанию",
        description="Проверка, что по умолчанию API возвращает только опубликованные фильмы (`published: true`).",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_published_default(self, api_manager):
        with allure.step("Отправка GET-запроса без параметра 'published'"):
            response = api_manager.movies_api.get_movies()
        movies_page = assert_model(response, MoviesPage)
        with allure.step("Проверка, что все полученные фильмы имеют статус 'published: true'"):
            assert movies_page.movies
            assert all(movie.published for movie in movies_page.movies)

    @allure_test_details(
        story="Фильтрация",
        title="Проверка фильтрации неопубликованных фильмов",
        description="Проверка, что при запросе с флагом 'published=false' в ответе приходят только неопубликованные фильмы.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_movies_unpublished(self, admin_api_manager, created_movie_unpublished):
        # requests would serialize a Python bool as "False", which the API does not recognise as a boolean.
        params = {"published": "false", **NEWEST_MOVIES}
        with allure.step("Запрос списка неопубликованных фильмов"):
            movies_page = assert_model(admin_api_manager.movies_api.get_movies(params=params), MoviesPage)

        with allure.step("Проверка, что созданный фильм найден и все фильмы имеют статус 'published: false'"):
            assert created_movie_unpublished.id in {movie.id for movie in movies_page.movies}
            assert not any(movie.published for movie in movies_page.movies)

    @allure_test_details(
        story="Невалидные параметры запроса",
        title="Проверка запроса с невалидным размером страницы",
        description="Проверка, что API возвращает ошибку 400 при некорректном значении `pageSize`.",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("params", [{"pageSize": "abc"}, {"pageSize": 0}, {"pageSize": 21}])
    def test_invalid_page_size(self, api_manager, params):
        allure.dynamic.title(f"Проверка невалидного pageSize: {params['pageSize']}")
        with allure.step(f"Отправка GET-запроса с невалидным размером страницы: {params}"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        with allure.step("Проверка, что ответ содержит ошибку 400 и упоминание 'pageSize'"):
            assert "pageSize" in assert_error_response(response, 400).message_text

    @allure_test_details(
        story="Невалидные параметры запроса",
        title="Проверка запроса с невалидной локацией",
        description="Проверка, что API возвращает ошибку 400 при передаче несуществующей локации.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_location(self, api_manager):
        params = {"locations": ["NY"]}
        with allure.step(f"Отправка GET-запроса с невалидной локацией: {params}"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Невалидные параметры запроса",
        title="Проверка запроса с невалидным значением сортировки",
        description="Проверка, что API возвращает ошибку 400, если в `createdAt` передано не 'asc' или 'desc'.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_created_at_enum(self, api_manager):
        params = {"createdAt": "random"}
        with allure.step(f"Отправка GET-запроса с невалидным значением сортировки: {params}"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        assert_error_response(response, 400)

    @allure_test_details(
        story="Невалидные параметры запроса",
        title="Проверка запроса с невалидным ID жанра",
        description="Проверка, что API возвращает ошибку 400 при некорректном значении `genreId`.",
        severity=allure.severity_level.MINOR,
    )
    def test_invalid_genre_id(self, api_manager):
        params = {"genreId": 0}
        with allure.step(f"Отправка GET-запроса с невалидным ID жанра: {params}"):
            response = api_manager.movies_api.get_movies(params=params, expected_status=400)
        with allure.step("Проверка, что ответ содержит ошибку 400 и упоминание 'genreId'"):
            assert "genreId" in assert_error_response(response, 400).message_text
