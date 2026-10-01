import allure
import pytest

from tests.utils.assertions import assert_error_response
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Создание фильма")
class TestCreateMovie:
    @allure_test_details(
        story="Успешное создание фильма",
        title="Проверка создания фильма с валидными данными",
        description="""
        Проверка успешного создания нового фильма администратором.
        Шаги:
        1. Отправка POST-запроса на создание фильма с корректными данными.
        2. Проверка, что API возвращает статус 201 и данные созданного фильма.
        3. Сравнение данных в ответе с отправленными данными.
        4. Очистка: удаление созданного фильма после теста.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_movie_success(self, movie_factory, movie_payload, session_genre):
        with allure.step("Отправка запроса на создание нового фильма"):
            created_movie = movie_factory.create(movie_payload)

        with allure.step("Проверка данных созданного фильма в ответе"):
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
        story="Попытка создания фильма неавторизованным пользователем",
        title="Проверка ошибки создания фильма без авторизации",
        description="Проверка, что неавторизованный пользователь получает ошибку 401 при попытке создать фильм.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_movie_unauthorized(self, api_manager, movie_payload):
        with allure.step("Попытка создания фильма без токена авторизации"):
            response = api_manager.movies_api.create_movie(movie_data=movie_payload, expected_status=401)
        assert_error_response(response, 401)

    @allure_test_details(
        story="Попытка создания фильма пользователем без прав",
        title="Проверка ошибки создания фильма пользователем с ролью USER",
        description="Проверка, что авторизованный пользователь без роли ADMIN получает 403 при попытке создать фильм.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_movie_forbidden_for_user(self, logged_in_user, movie_payload):
        api_manager, _ = logged_in_user
        with allure.step("Попытка создания фильма от имени обычного пользователя"):
            response = api_manager.movies_api.create_movie(movie_data=movie_payload, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Попытка создания фильма с дублирующимся названием",
        title="Проверка ошибки создания фильма с дублирующимся названием",
        description="Проверка, что система возвращает ошибку 409 Conflict при попытке создать фильм с уже существующим названием.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_movie_conflict_duplicate_name(self, admin_api_manager, created_movie, movie_payload):
        duplicate_payload = movie_payload.model_copy(update={"name": created_movie.name})

        with allure.step("Попытка создания фильма с дублирующимся названием"):
            response = admin_api_manager.movies_api.create_movie(movie_data=duplicate_payload, expected_status=409)

        error = assert_error_response(response, 409)
        assert "уже существует" in error.message_text

    @allure_test_details(
        story="Попытка создания фильма с неполными данными",
        title="Проверка ошибки создания фильма с пустым телом запроса",
        description="Проверка, что система возвращает ошибку 400 Bad Request при отправке пустого тела запроса.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_movie_bad_request_empty_body(self, admin_api_manager):
        with allure.step("Отправка запроса на создание фильма с пустым телом"):
            response = admin_api_manager.movies_api.create_movie(movie_data={}, expected_status=400)

        with allure.step("Проверка, что в ошибке перечислены все обязательные поля"):
            error_text = assert_error_response(response, 400).message_text
            for required_field in ("name", "description", "price", "location", "genreId"):
                assert required_field in error_text, f"В ошибке валидации не упомянуто поле {required_field}"

    @allure_test_details(
        story="Попытка создания фильма с неполными данными",
        title="Проверка ошибки создания фильма с отсутствующим обязательным полем",
        description="Проверка, что система возвращает ошибку 400 и называет отсутствующее обязательное поле.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("missing_field", ["name", "description", "price", "location", "genreId"])
    def test_create_movie_bad_request_missing_field(self, admin_api_manager, movie_payload, missing_field):
        allure.dynamic.title(f"Проверка создания фильма без обязательного поля: '{missing_field}'")
        invalid_payload = movie_payload.model_dump(by_alias=True)
        del invalid_payload[missing_field]

        with allure.step("Отправка запроса на создание фильма с отсутствующим полем"):
            response = admin_api_manager.movies_api.create_movie(movie_data=invalid_payload, expected_status=400)

        error = assert_error_response(response, 400)
        assert missing_field in error.message_text, "Ошибка валидации должна называть отсутствующее поле"

    @allure_test_details(
        story="Попытка создания фильма с невалидными типами данных",
        title="Проверка создания фильма с невалидными типами данных в полях",
        description="Проверка, что система возвращает ошибку 400 Bad Request и называет поле с неверным типом данных.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize(
        "field_to_break, invalid_value",
        [("name", 12345), ("price", "сто рублей"), ("location", "New York"), ("genreId", "первый жанр")],
    )
    def test_create_movie_bad_request_invalid_types(
        self, admin_api_manager, movie_payload, field_to_break, invalid_value
    ):
        allure.dynamic.title(f"Проверка создания фильма с невалидным полем: '{field_to_break}'")
        invalid_payload = movie_payload.model_dump(by_alias=True) | {field_to_break: invalid_value}

        with allure.step(f"Отправка запроса с '{field_to_break}'={invalid_value!r}"):
            response = admin_api_manager.movies_api.create_movie(movie_data=invalid_payload, expected_status=400)

        error = assert_error_response(response, 400)
        assert field_to_break in error.message_text, "Ошибка валидации должна называть невалидное поле"
