import allure

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.response_models import GenreResponse
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import MovieDataGenerator
from tests.utils.decorators import allure_test_details


@allure.epic("Жанры")
@allure.feature("Жанры фильмов")
class TestGenres:
    @allure_test_details(
        story="Получение жанров",
        title="Проверка получения списка жанров",
        description="Проверка, что список жанров доступен без авторизации и содержит ранее созданный жанр.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_genres_list(self, api_manager, session_genre):
        with allure.step("Запрос списка жанров"):
            genres = assert_model(api_manager.movies_api.get_genres(expected_status=200), list)
        assert session_genre in genres, "Созданный жанр отсутствует в списке жанров"

    @allure_test_details(
        story="Получение жанра",
        title="Проверка получения жанра по ID",
        description="Проверка, что API возвращает жанр по его ID.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_genre_by_id(self, api_manager, session_genre):
        with allure.step("Запрос жанра по ID"):
            response = api_manager.movies_api.get_genre_by_id(session_genre.id, expected_status=200)
        assert assert_model(response, GenreResponse) == session_genre

    @allure_test_details(
        story="Создание жанра",
        title="Проверка создания и удаления жанра",
        description="Проверка, что администратор может создать жанр и после удаления он становится недоступен.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_and_delete_genre(self, api_manager, genre_factory):
        genre_name = MovieDataGenerator.generate_genre_name()

        with allure.step("Создание жанра"):
            created_genre = genre_factory.create(genre_name)
        assert created_genre.name == genre_name

        with allure.step("Удаление жанра"):
            deleted_genre = genre_factory.delete(created_genre.id)
        assert deleted_genre == created_genre

        with allure.step("Проверка, что удалённый жанр больше не находится"):
            response = api_manager.movies_api.get_genre_by_id(created_genre.id, expected_status=404)
        assert_error_response(response, 404)


@allure.epic("Жанры")
@allure.feature("Жанры фильмов")
class TestGenreErrors:
    @allure_test_details(
        story="Ошибки создания жанра",
        title="Проверка ошибки создания жанра без авторизации",
        description="Проверка, что неавторизованный запрос на создание жанра получает 401.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_genre_unauthorized(self, api_manager):
        genre_payload = {"name": MovieDataGenerator.generate_genre_name()}
        with allure.step("Создание жанра без токена авторизации"):
            response = api_manager.movies_api.create_genre(genre_payload, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Ошибки создания жанра",
        title="Проверка ошибки создания жанра пользователем с ролью USER",
        description="Проверка, что пользователь без роли ADMIN получает 403 при создании жанра.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_genre_forbidden_for_user(self, logged_in_user):
        api_manager, _ = logged_in_user
        genre_payload = {"name": MovieDataGenerator.generate_genre_name()}
        with allure.step("Создание жанра от имени обычного пользователя"):
            response = api_manager.movies_api.create_genre(genre_payload, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Ошибки создания жанра",
        title="Проверка ошибки создания жанра с уже существующим названием",
        description="Проверка, что повторное создание жанра с тем же названием возвращает 409.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_genre_duplicate_name(self, admin_api_manager, session_genre):
        with allure.step("Создание жанра с названием существующего жанра"):
            response = admin_api_manager.movies_api.create_genre({"name": session_genre.name}, expected_status=409)
        assert_error_response(response, 409)

    @allure_test_details(
        story="Ошибки создания жанра",
        title="Проверка ошибки создания жанра без названия",
        description="Проверка, что запрос без поля name отклоняется с ошибкой 400, в которой названо это поле.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_genre_without_name(self, admin_api_manager):
        with allure.step("Создание жанра с пустым телом запроса"):
            response = admin_api_manager.movies_api.create_genre({}, expected_status=400)
        assert "name" in assert_error_response(response, 400).message_text

    @allure_test_details(
        story="Ошибки получения жанра",
        title="Проверка ошибки получения несуществующего жанра",
        description="Проверка, что GET /genres/{id} возвращает 404 для неизвестного ID.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_non_existent_genre(self, api_manager):
        with allure.step("Запрос жанра с несуществующим ID"):
            response = api_manager.movies_api.get_genre_by_id(NON_EXISTENT_ID, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Ошибки удаления жанра",
        title="Проверка ошибки удаления несуществующего жанра",
        description="Проверка, что DELETE /genres/{id} возвращает 404 для неизвестного ID.",
        severity=allure.severity_level.NORMAL,
    )
    def test_delete_non_existent_genre(self, admin_api_manager):
        with allure.step("Удаление жанра с несуществующим ID"):
            response = admin_api_manager.movies_api.delete_genre(NON_EXISTENT_ID, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Ошибки удаления жанра",
        title="Проверка ошибки удаления жанра без авторизации",
        description="Проверка, что неавторизованный запрос на удаление жанра получает 401, а жанр остаётся.",
        severity=allure.severity_level.NORMAL,
    )
    def test_delete_genre_unauthorized(self, api_manager, session_genre):
        with allure.step("Попытка удалить жанр без токена авторизации"):
            response = api_manager.movies_api.delete_genre(session_genre.id, expected_status=401)
        assert_error_response(response, 401)

        with allure.step("Проверка, что жанр не удалён"):
            assert_model(api_manager.movies_api.get_genre_by_id(session_genre.id, expected_status=200), GenreResponse)
