import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import MovieWithReviews
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Получение фильма по ID")
class TestGetMovieById:
    @allure_test_details(
        story="Успешное получение фильма по ID",
        title="Проверка успешного получения существующего фильма по его ID",
        description="""
        Проверка, что фильм доступен по ID без авторизации и совпадает с созданным.
        Шаги:
        1. Создание фильма через фикстуру.
        2. Отправка GET-запроса с ID созданного фильма без токена.
        3. Сравнение всех полей полученного фильма с данными изначального.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_get_existing_movie_by_id(self, api_manager, created_movie):
        with allure.step(f"Отправка запроса на получение фильма с ID: {created_movie.id}"):
            response = api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200)

        with allure.step("Проверка, что данные полученного фильма соответствуют созданному"):
            fetched_movie = assert_model(response, MovieWithReviews)
            assert fetched_movie.model_dump(exclude={"reviews"}) == created_movie.model_dump()
            assert fetched_movie.reviews == [], "У нового фильма не должно быть отзывов"

    @allure_test_details(
        story="Попытка получения несуществующего фильма",
        title="Проверка ошибки получения фильма с несуществующим ID",
        description="Проверка, что система возвращает ошибку 404 Not Found при запросе фильма с ID, которого нет в базе.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("non_existent_id", [0, -1, NON_EXISTENT_ID])
    def test_get_movie_not_found(self, api_manager, non_existent_id):
        allure.dynamic.title(f"Проверка получения фильма с несуществующим ID: {non_existent_id}")
        with allure.step(f"Попытка получения фильма с несуществующим ID: {non_existent_id}"):
            response = api_manager.movies_api.get_movie_by_id(non_existent_id, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Попытка получения фильма с невалидным форматом ID",
        title="Проверка ошибки получения фильма с нецелочисленным форматом ID",
        description="Проверка, что система возвращает ошибку 400 при запросе фильма с ID неверного формата (не целое число).",
        severity=allure.severity_level.MINOR,
    )
    @pytest.mark.parametrize("invalid_id", ["abc", "null"])
    @pytest.mark.xfail(reason="API возвращает 500 на нечисловой ID фильма — ошибка сервера", strict=True)
    def test_get_movie_with_non_numeric_id(self, api_manager, invalid_id):
        with allure.step(f"Попытка получения фильма по невалидному ID: '{invalid_id}'"):
            response = api_manager.movies_api.get_movie_by_id(movie_id=invalid_id, expected_status=400)
        assert_error_response(response, 400)
