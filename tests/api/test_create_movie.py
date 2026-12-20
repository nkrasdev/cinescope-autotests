import allure
import pytest

from tests.utils.assertions import assert_error_response
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Создание фильма")
class TestCreateMovie:
    @allure_test_details(
        story="Новый фильм",
        title="Администратор создаёт фильм",
        description="API возвращает 201, присваивает фильму ID и нулевой рейтинг. Остальные данные совпадают с запросом.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_movie_success(self, movie_factory, movie_payload, session_genre):
        with allure.step("Создать фильм от имени администратора"):
            created_movie = movie_factory.create(movie_payload)

        with allure.step("Сверить данные фильма, жанр и начальный рейтинг"):
            assert created_movie.id > 0
            assert created_movie.name == movie_payload.name
            assert created_movie.description == movie_payload.description
            assert created_movie.price == movie_payload.price
            assert created_movie.location == movie_payload.location
            assert created_movie.genre_id == movie_payload.genre_id
            assert created_movie.genre.name == session_genre.name
            assert created_movie.published == movie_payload.published
            assert created_movie.rating == 0

    @allure_test_details(
        story="Права доступа",
        title="Гость не может создать фильм",
        description="Запрос на создание фильма без токена возвращает 401.",
    )
    def test_create_movie_unauthorized(self, api_manager, movie_payload):
        with allure.step("Создать фильм без токена"):
            response = api_manager.movies_api.create_movie(movie_data=movie_payload, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может создать фильм",
        description="Если у пользователя нет прав администратора, API возвращает 403.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_movie_forbidden_for_user(self, logged_in_user, movie_payload):
        api_manager, _ = logged_in_user
        with allure.step("Создать фильм с ролью USER"):
            response = api_manager.movies_api.create_movie(movie_data=movie_payload, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Название фильма",
        title="API отклоняет фильм с занятым названием",
        description="API возвращает 409 и сообщает, что фильм уже существует.",
    )
    def test_create_movie_conflict_duplicate_name(self, admin_api_manager, created_movie, movie_payload):
        duplicate_payload = movie_payload.model_copy(update={"name": created_movie.name})

        with allure.step("Создать второй фильм с тем же названием"):
            response = admin_api_manager.movies_api.create_movie(movie_data=duplicate_payload, expected_status=409)

        error = assert_error_response(response, 409)
        assert "уже существует" in error.message_text

    @allure_test_details(
        story="Данные фильма",
        title="API перечисляет обязательные поля при создании фильма без данных",
        description="В ответе с кодом 400 указаны name, description, price, location и genreId.",
    )
    def test_create_movie_bad_request_empty_body(self, admin_api_manager):
        with allure.step("Отправить пустой объект вместо данных фильма"):
            response = admin_api_manager.movies_api.create_movie(movie_data={}, expected_status=400)

        with allure.step("Сверить список обязательных полей"):
            error_text = assert_error_response(response, 400).message_text
            for required_field in ("name", "description", "price", "location", "genreId"):
                assert required_field in error_text, f"В ошибке валидации не упомянуто поле {required_field}"

    @allure_test_details(
        story="Данные фильма",
        title="API отклоняет создание фильма без поля {missing_field}",
        description="API возвращает 400 и называет пропущенное поле.",
    )
    @pytest.mark.parametrize("missing_field", ["name", "description", "price", "location", "genreId"])
    def test_create_movie_bad_request_missing_field(self, admin_api_manager, movie_payload, missing_field):
        invalid_payload = movie_payload.model_dump(by_alias=True)
        del invalid_payload[missing_field]

        with allure.step(f"Создать фильм без поля {missing_field}"):
            response = admin_api_manager.movies_api.create_movie(movie_data=invalid_payload, expected_status=400)

        error = assert_error_response(response, 400)
        assert missing_field in error.message_text, "Ошибка валидации должна называть отсутствующее поле"

    @allure_test_details(
        story="Данные фильма",
        title="API отклоняет создание фильма с неверным значением поля {field_to_break}",
        description="API возвращает 400 и указывает поле, значение которого не прошло проверку.",
    )
    @pytest.mark.parametrize(
        "field_to_break, invalid_value",
        [("name", 12345), ("price", "сто рублей"), ("location", "New York"), ("genreId", "первый жанр")],
    )
    def test_create_movie_bad_request_invalid_types(
        self, admin_api_manager, movie_payload, field_to_break, invalid_value
    ):
        invalid_payload = movie_payload.model_dump(by_alias=True) | {field_to_break: invalid_value}

        with allure.step(f"Создать фильм со значением {field_to_break}={invalid_value!r}"):
            response = admin_api_manager.movies_api.create_movie(movie_data=invalid_payload, expected_status=400)

        error = assert_error_response(response, 400)
        assert field_to_break in error.message_text, "Ошибка валидации должна называть невалидное поле"
