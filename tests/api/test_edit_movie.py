import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import Movie, MovieWithReviews
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.data_generator import MovieDataGenerator
from tests.utils.decorators import allure_test_details


@allure.epic("Фильмы")
@allure.feature("Редактирование фильма")
class TestEditMovie:
    @allure_test_details(
        story="Успешное редактирование фильма",
        title="Проверка успешного редактирования названия фильма",
        description="""
        Проверка, что администратор может успешно отредактировать название существующего фильма.
        Шаги:
        1. Создание фильма через фикстуру.
        2. Генерация нового названия и отправка PATCH-запроса на редактирование.
        3. Проверка, что API возвращает статус 200 и обновленные данные фильма.
        4. Проверка, что название действительно изменилось.
        5. Повторное получение фильма по ID для подтверждения сохранения изменений в базе.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_edit_movie_name_success(self, admin_api_manager, created_movie, faker_instance):
        movie_id = created_movie.id
        new_name = f"Обновлено {MovieDataGenerator.generate_random_title(faker_instance)}"

        with allure.step(f"Отправка запроса на редактирование фильма с ID {movie_id}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=movie_id, update_payload={"name": new_name}, expected_status=200
            )

        with allure.step("Проверка данных в ответе API"):
            edited_movie = assert_model(response, Movie)
            assert edited_movie.id == movie_id, "ID не должен меняться после редактирования"
            assert edited_movie.name == new_name, "Название фильма должно было обновиться"
            assert edited_movie.description == created_movie.description, "Описание не должно было измениться"
            assert edited_movie.price == created_movie.price, "Цена не должна была измениться"

        with allure.step("Контрольная проверка: повторное получение фильма по ID"):
            fetched_movie = assert_model(
                admin_api_manager.movies_api.get_movie_by_id(movie_id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == new_name, "Изменения не сохранились в базе данных"

    @allure_test_details(
        story="Попытка редактирования фильма неавторизованным пользователем",
        title="Проверка ошибки редактирования фильма без авторизации",
        description="Проверка, что неавторизованный пользователь получает 401, а фильм не меняется.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_movie_unauthorized(self, api_manager, created_movie):
        with allure.step(f"Попытка редактирования фильма с ID {created_movie.id} без токена авторизации"):
            response = api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload={"name": "Новое имя"}, expected_status=401
            )
        assert_error_response(response, 401)

        with allure.step("Проверка, что название фильма не изменилось"):
            fetched_movie = assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == created_movie.name

    @allure_test_details(
        story="Попытка редактирования фильма пользователем без прав",
        title="Проверка ошибки редактирования фильма пользователем с ролью USER",
        description="Проверка, что пользователь без роли ADMIN получает 403 при попытке отредактировать фильм.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_edit_movie_forbidden_for_user(self, logged_in_user, created_movie):
        api_manager, _ = logged_in_user
        with allure.step("Попытка редактирования фильма от имени обычного пользователя"):
            response = api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload={"name": "Новое имя"}, expected_status=403
            )
        assert_error_response(response, 403)

    @allure_test_details(
        story="Попытка редактирования несуществующего фильма",
        title="Проверка ошибки редактирования фильма с несуществующим ID",
        description="Проверка, что система возвращает ошибку 404 Not Found при попытке отредактировать фильм с ID, которого нет в базе.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_non_existent_movie(self, admin_api_manager):
        with allure.step(f"Попытка редактирования фильма с несуществующим ID: {NON_EXISTENT_ID}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=NON_EXISTENT_ID, update_payload={"name": "Неважно"}, expected_status=404
            )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Попытка редактирования фильма с невалидными данными",
        title="Проверка редактирования фильма с невалидными типами данных в полях",
        description="Проверка, что система возвращает ошибку 400 Bad Request при отправке неверных типов данных в полях.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize(
        "invalid_update_payload",
        [{"price": "дорого"}, {"location": "PARIS"}, {"genreId": "боевик"}, {"name": 12345}],
        ids=["price", "location", "genreId", "name"],
    )
    def test_edit_movie_with_invalid_data(self, admin_api_manager, created_movie, invalid_update_payload):
        field_name = next(iter(invalid_update_payload))
        allure.dynamic.title(f"Редактирование с невалидным полем: '{field_name}'")

        with allure.step(f"Попытка редактирования фильма с невалидными данными: {invalid_update_payload}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload=invalid_update_payload, expected_status=400
            )
        assert_error_response(response, 400)

        with allure.step("Проверка, что фильм не изменился"):
            fetched_movie = assert_model(
                admin_api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == created_movie.name
            assert fetched_movie.price == created_movie.price
            assert fetched_movie.location == created_movie.location
            assert fetched_movie.genre_id == created_movie.genre_id
