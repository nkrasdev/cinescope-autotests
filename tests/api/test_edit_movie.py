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
        story="Название фильма",
        title="Администратор меняет название фильма",
        description="ID, описание и цена остаются прежними. Повторный запрос возвращает новое название.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_edit_movie_name_success(self, admin_api_manager, created_movie, faker_instance):
        movie_id = created_movie.id
        new_name = f"Обновлено {MovieDataGenerator.generate_random_title(faker_instance)}"

        with allure.step(f"Переименовать фильм с ID {movie_id}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=movie_id, update_payload={"name": new_name}, expected_status=200
            )

        with allure.step("Сверить название, ID, описание и цену"):
            edited_movie = assert_model(response, Movie)
            assert edited_movie.id == movie_id, "ID не должен меняться после редактирования"
            assert edited_movie.name == new_name, "Название фильма должно было обновиться"
            assert edited_movie.description == created_movie.description, "Описание не должно было измениться"
            assert edited_movie.price == created_movie.price, "Цена не должна была измениться"

        with allure.step("Запросить фильм по ID и сверить новое название"):
            fetched_movie = assert_model(
                admin_api_manager.movies_api.get_movie_by_id(movie_id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == new_name, "Изменения не сохранились в базе данных"

    @allure_test_details(
        story="Права доступа",
        title="Гость не может переименовать фильм",
        description="Без токена API возвращает 401. Название фильма остаётся прежним.",
    )
    def test_edit_movie_unauthorized(self, api_manager, created_movie):
        with allure.step("Переименовать фильм без токена"):
            response = api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload={"name": "Новое имя"}, expected_status=401
            )
        assert_error_response(response, 401)

        with allure.step("Проверить, что название не изменилось"):
            fetched_movie = assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == created_movie.name

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может переименовать фильм",
        description="Без прав администратора API возвращает 403. Название фильма остаётся прежним.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_edit_movie_forbidden_for_user(self, logged_in_user, created_movie):
        api_manager, _ = logged_in_user
        with allure.step("Переименовать фильм с ролью USER"):
            response = api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload={"name": "Новое имя"}, expected_status=403
            )
        assert_error_response(response, 403)

        with allure.step("Проверить, что название не изменилось"):
            fetched_movie = assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == created_movie.name

    @allure_test_details(
        story="Идентификатор фильма",
        title="API отклоняет изменение несуществующего фильма",
        description="Если в каталоге нет фильма с таким ID, API возвращает 404.",
    )
    def test_edit_non_existent_movie(self, admin_api_manager):
        with allure.step(f"Переименовать фильм с ID {NON_EXISTENT_ID}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=NON_EXISTENT_ID, update_payload={"name": "Неважно"}, expected_status=404
            )
        assert_error_response(response, 404)

    @allure_test_details(
        story="Данные фильма",
        title="API отклоняет изменение фильма с неверным значением поля {param_id}",
        description="API возвращает 400. Название, цена, место показа и жанр фильма остаются прежними.",
    )
    @pytest.mark.parametrize(
        "invalid_update_payload",
        [{"price": "дорого"}, {"location": "PARIS"}, {"genreId": "боевик"}, {"name": 12345}],
        ids=["price", "location", "genreId", "name"],
    )
    def test_edit_movie_with_invalid_data(self, admin_api_manager, created_movie, invalid_update_payload):
        field_name = next(iter(invalid_update_payload))

        with allure.step(f"Передать неверное значение поля {field_name}"):
            response = admin_api_manager.movies_api.edit_movie(
                movie_id=created_movie.id, update_payload=invalid_update_payload, expected_status=400
            )
        assert_error_response(response, 400)

        with allure.step("Сверить данные фильма с исходными"):
            fetched_movie = assert_model(
                admin_api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert fetched_movie.name == created_movie.name
            assert fetched_movie.price == created_movie.price
            assert fetched_movie.location == created_movie.location
            assert fetched_movie.genre_id == created_movie.genre_id
