import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import MovieWithReviews
from tests.models.response_models import DeletedResource
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Удаление фильма")
class TestDeleteMovie:
    @allure_test_details(
        story="Успешное удаление фильма",
        title="Проверка успешного удаления фильма администратором",
        description="""
        Проверка полного цикла успешного удаления фильма.
        Шаги:
        1. Создание нового фильма для теста.
        2. Отправка DELETE-запроса на удаление этого фильма.
        3. Проверка, что API возвращает статус 200 и ID удаленного фильма.
        4. Проверка, что фильм действительно удален (попытка получить его по ID возвращает 404).
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_delete_movie_success(self, admin_api_manager, created_movie, movie_factory):
        movie_id = created_movie.id

        with allure.step(f"Отправка запроса на удаление фильма с ID: {movie_id}"):
            response = admin_api_manager.movies_api.delete_movie(movie_id=movie_id, expected_status=200)
            movie_factory.mark_deleted(movie_id)
        assert assert_model(response, DeletedResource).id == movie_id

        with allure.step("Проверка, что фильм действительно удален (GET-запрос возвращает 404)"):
            get_response = admin_api_manager.movies_api.get_movie_by_id(movie_id=movie_id, expected_status=404)
        assert_error_response(get_response, 404)

    @allure_test_details(
        story="Попытка удаления фильма неавторизованным пользователем",
        title="Проверка ошибки удаления фильма без авторизации",
        description="Проверка, что неавторизованный пользователь получает 401, а фильм остаётся доступным.",
        severity=allure.severity_level.NORMAL,
    )
    def test_delete_movie_unauthorized(self, api_manager, created_movie):
        with allure.step(f"Попытка удаления фильма с ID {created_movie.id} без токена авторизации"):
            response = api_manager.movies_api.delete_movie(movie_id=created_movie.id, expected_status=401)
        assert_error_response(response, 401)

        with allure.step("Проверка, что фильм не удалён"):
            assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )

    @allure_test_details(
        story="Попытка удаления фильма пользователем без прав",
        title="Проверка ошибки удаления фильма пользователем с ролью USER",
        description="Проверка, что пользователь без роли ADMIN получает 403, а фильм остаётся доступным.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_delete_movie_forbidden_for_user(self, logged_in_user, created_movie):
        api_manager, _ = logged_in_user
        with allure.step("Попытка удаления фильма от имени обычного пользователя"):
            response = api_manager.movies_api.delete_movie(movie_id=created_movie.id, expected_status=403)
        assert_error_response(response, 403)

        with allure.step("Проверка, что фильм не удалён"):
            assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )

    @allure_test_details(
        story="Попытка удаления несуществующего фильма",
        title="Проверка ошибки удаления фильма с несуществующим ID",
        description="Проверка, что система возвращает ошибку 404 Not Found при попытке удалить фильм с ID, которого нет в базе.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("non_existent_id", [0, -1, NON_EXISTENT_ID])
    def test_delete_non_existent_movie(self, admin_api_manager, non_existent_id):
        allure.dynamic.title(f"Проверка удаления фильма с несуществующим ID: {non_existent_id}")
        with allure.step(f"Попытка удаления фильма с несуществующим ID: {non_existent_id}"):
            response = admin_api_manager.movies_api.delete_movie(movie_id=non_existent_id, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Попытка удаления фильма с невалидным ID",
        title="Проверка ошибки удаления фильма с нечисловым ID",
        description="Проверка, что запрос на удаление с нечисловым ID не приводит к ошибке сервера и отклоняется как 404.",
        severity=allure.severity_level.MINOR,
    )
    def test_delete_movie_with_non_numeric_id(self, admin_api_manager):
        with allure.step("Попытка удаления фильма с ID 'abc'"):
            response = admin_api_manager.movies_api.delete_movie(movie_id="abc", expected_status=404)
        assert_error_response(response, 404)
