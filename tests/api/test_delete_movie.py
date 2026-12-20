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
        story="Удаление из каталога",
        title="Администратор удаляет фильм из каталога",
        description="API возвращает 200 и ID удалённого фильма. Запрос по этому ID возвращает 404.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_delete_movie_success(self, admin_api_manager, created_movie, movie_factory):
        movie_id = created_movie.id

        with allure.step(f"Удалить фильм с ID {movie_id}"):
            response = admin_api_manager.movies_api.delete_movie(movie_id=movie_id, expected_status=200)
            movie_factory.mark_deleted(movie_id)
        assert assert_model(response, DeletedResource).id == movie_id

        with allure.step("Запросить удалённый фильм по ID"):
            get_response = admin_api_manager.movies_api.get_movie_by_id(movie_id=movie_id, expected_status=404)
        assert_error_response(get_response, 404)

    @allure_test_details(
        story="Права доступа",
        title="Гость не может удалить фильм",
        description="Без токена API возвращает 401. Фильм остаётся доступен по ID.",
    )
    def test_delete_movie_unauthorized(self, api_manager, created_movie):
        with allure.step("Удалить фильм без токена"):
            response = api_manager.movies_api.delete_movie(movie_id=created_movie.id, expected_status=401)
        assert_error_response(response, 401)

        with allure.step("Проверить, что фильм остался в каталоге"):
            assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может удалить фильм",
        description="Без прав администратора API возвращает 403. Фильм остаётся доступен по ID.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_delete_movie_forbidden_for_user(self, logged_in_user, created_movie):
        api_manager, _ = logged_in_user
        with allure.step("Удалить фильм с ролью USER"):
            response = api_manager.movies_api.delete_movie(movie_id=created_movie.id, expected_status=403)
        assert_error_response(response, 403)

        with allure.step("Проверить, что фильм остался в каталоге"):
            assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )

    @allure_test_details(
        story="Идентификатор фильма",
        title="API отклоняет удаление фильма с неизвестным ID {non_existent_id}",
        description="Если в каталоге нет фильма с таким ID, API возвращает 404.",
    )
    @pytest.mark.parametrize("non_existent_id", [0, -1, NON_EXISTENT_ID])
    def test_delete_non_existent_movie(self, admin_api_manager, non_existent_id):
        with allure.step(f"Удалить фильм с ID {non_existent_id}"):
            response = admin_api_manager.movies_api.delete_movie(movie_id=non_existent_id, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Идентификатор фильма",
        title="API отклоняет удаление фильма с нечисловым ID",
        description="При удалении фильма с ID «abc» API возвращает 404.",
        severity=allure.severity_level.MINOR,
    )
    def test_delete_movie_with_non_numeric_id(self, admin_api_manager):
        with allure.step("Удалить фильм с ID «abc»"):
            response = admin_api_manager.movies_api.delete_movie(movie_id="abc", expected_status=404)
        assert_error_response(response, 404)
