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
        story="Просмотр жанров",
        title="Гость видит новый жанр в списке",
        description="Запрос без токена возвращает 200. В списке есть жанр с нужным ID и названием.",
    )
    def test_get_genres_list(self, api_manager, session_genre):
        with allure.step("Запросить список жанров без токена"):
            genres = assert_model(api_manager.movies_api.get_genres(expected_status=200), list)
        assert session_genre in genres, "Созданный жанр отсутствует в списке жанров"

    @allure_test_details(
        story="Просмотр жанров",
        title="Гость получает жанр по ID",
        description="ID и название в ответе совпадают с данными созданного жанра.",
    )
    def test_get_genre_by_id(self, api_manager, session_genre):
        with allure.step("Запросить жанр по ID без токена"):
            response = api_manager.movies_api.get_genre_by_id(session_genre.id, expected_status=200)
        assert assert_model(response, GenreResponse) == session_genre

    @allure_test_details(
        story="Управление жанрами",
        title="Администратор создаёт и удаляет жанр",
        description="При удалении API возвращает данные созданного жанра. Затем запрос по его ID возвращает 404.",
    )
    def test_create_and_delete_genre(self, api_manager, genre_factory):
        genre_name = MovieDataGenerator.generate_genre_name()

        with allure.step("Создать жанр с уникальным названием"):
            created_genre = genre_factory.create(genre_name)
        assert created_genre.name == genre_name

        with allure.step("Удалить созданный жанр"):
            deleted_genre = genre_factory.delete(created_genre.id)
        assert deleted_genre == created_genre

        with allure.step("Запросить удалённый жанр по ID"):
            response = api_manager.movies_api.get_genre_by_id(created_genre.id, expected_status=404)
        assert_error_response(response, 404)


@allure.epic("Жанры")
@allure.feature("Жанры фильмов")
class TestGenreErrors:
    @allure_test_details(
        story="Права доступа",
        title="Гость не может создать жанр",
        description="Запрос на создание жанра без токена возвращает 401.",
    )
    def test_create_genre_unauthorized(self, api_manager):
        genre_payload = {"name": MovieDataGenerator.generate_genre_name()}
        with allure.step("Создать жанр без токена"):
            response = api_manager.movies_api.create_genre(genre_payload, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может создать жанр",
        description="Без прав администратора API возвращает 403.",
    )
    def test_create_genre_forbidden_for_user(self, logged_in_user):
        api_manager, _ = logged_in_user
        genre_payload = {"name": MovieDataGenerator.generate_genre_name()}
        with allure.step("Создать жанр с ролью USER"):
            response = api_manager.movies_api.create_genre(genre_payload, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Название жанра",
        title="API отклоняет жанр с занятым названием",
        description="Если жанр с таким названием уже есть, API возвращает 409.",
    )
    def test_create_genre_duplicate_name(self, admin_api_manager, session_genre):
        with allure.step("Создать второй жанр с тем же названием"):
            response = admin_api_manager.movies_api.create_genre({"name": session_genre.name}, expected_status=409)
        assert_error_response(response, 409)

    @allure_test_details(
        story="Название жанра",
        title="API отклоняет создание жанра без названия",
        description="API возвращает 400 и указывает, что отсутствует поле name.",
    )
    def test_create_genre_without_name(self, admin_api_manager):
        with allure.step("Создать жанр без поля name"):
            response = admin_api_manager.movies_api.create_genre({}, expected_status=400)
        assert "name" in assert_error_response(response, 400).message_text

    @allure_test_details(
        story="Просмотр жанров",
        title="API возвращает 404 при запросе несуществующего жанра",
        description="Гость запрашивает жанр по ID, которого нет в каталоге.",
    )
    def test_get_non_existent_genre(self, api_manager):
        with allure.step("Запросить жанр с неизвестным ID"):
            response = api_manager.movies_api.get_genre_by_id(NON_EXISTENT_ID, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Управление жанрами",
        title="API отклоняет удаление несуществующего жанра",
        description="Если в каталоге нет жанра с указанным ID, API возвращает 404.",
    )
    def test_delete_non_existent_genre(self, admin_api_manager):
        with allure.step("Удалить жанр с неизвестным ID"):
            response = admin_api_manager.movies_api.delete_genre(NON_EXISTENT_ID, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Права доступа",
        title="Гость не может удалить жанр",
        description="Без токена API возвращает 401. Жанр остаётся доступен по ID.",
    )
    def test_delete_genre_unauthorized(self, api_manager, session_genre):
        with allure.step("Удалить жанр без токена"):
            response = api_manager.movies_api.delete_genre(session_genre.id, expected_status=401)
        assert_error_response(response, 401)

        with allure.step("Проверить, что жанр остался в каталоге"):
            assert_model(api_manager.movies_api.get_genre_by_id(session_genre.id, expected_status=200), GenreResponse)
