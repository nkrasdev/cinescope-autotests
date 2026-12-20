from datetime import UTC, datetime

import allure

from tests.clients.api_manager import ApiManager
from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import Genre, Movie
from tests.models.request_models import MovieCreate
from tests.utils.assertions import assert_error_response
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Моки")
class TestMockingExamples:
    @allure_test_details(
        story="Подмена ответа при создании",
        title="API не находит фильм, созданный только в моке",
        description="Клиент получает данные фильма без запроса на создание. Реальный запрос на удаление по этому ID возвращает 404.",
    )
    def test_delete_movie_from_mocked_creation(self, admin_api_manager: ApiManager, movie_payload: MovieCreate, mocker):
        with allure.step("Подготовить данные фильма с несуществующим ID"):
            fake_movie_id = NON_EXISTENT_ID
            fake_movie = Movie.model_validate(
                {
                    "id": fake_movie_id,
                    **movie_payload.model_dump(),
                    "genre": Genre(name="Жанр из мока"),
                    "created_at": datetime.now(UTC),
                    "rating": 0.0,
                }
            )

        with allure.step("Подменить ответ метода create_movie"):
            mocker.patch.object(admin_api_manager.movies_api, "create_movie", return_value=fake_movie)

        with allure.step("Получить фильм из мока"):
            created_movie_from_mock = admin_api_manager.movies_api.create_movie(movie_data=movie_payload)

            assert isinstance(created_movie_from_mock, Movie), (
                f"Мок должен был вернуть объект Movie, а не {type(created_movie_from_mock)}"
            )
            assert created_movie_from_mock.id == fake_movie_id
            assert created_movie_from_mock.name == movie_payload.name

        with allure.step("Удалить фильм по ID из мока через API"):
            delete_response = admin_api_manager.movies_api.delete_movie(
                movie_id=created_movie_from_mock.id, expected_status=404
            )

        with allure.step("Проверить код 404"):
            assert_error_response(delete_response, 404)
