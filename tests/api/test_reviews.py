import allure
import pytest

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import Movie, MovieWithReviews, Review
from tests.utils.assertions import assert_error_response, assert_model
from tests.utils.decorators import allure_test_details

REVIEW_PAYLOAD = {"rating": 5, "text": "Очень хороший фильм"}


def _public_reviews(api_manager, movie_id: int) -> list[Review]:
    return assert_model(api_manager.movies_api.get_reviews(movie_id, expected_status=200), list)


@allure.epic("Отзывы")
@allure.feature("Отзывы к фильмам")
class TestReviews:
    @allure_test_details(
        story="Получение отзывов",
        title="Проверка получения списка отзывов фильма без авторизации",
        description="Проверка, что у нового фильма список отзывов пуст и доступен без токена.",
        severity=allure.severity_level.NORMAL,
    )
    def test_get_reviews_of_new_movie(self, api_manager, created_movie: Movie):
        with allure.step("Запрос списка отзывов"):
            assert _public_reviews(api_manager, created_movie.id) == []

    @allure_test_details(
        story="Создание отзыва",
        title="Проверка успешного создания отзыва",
        description="""
        Проверка, что пользователь может оставить отзыв к фильму.
        Шаги:
        1. Авторизованный пользователь создаёт отзыв.
        2. Ответ содержит текст, оценку и автора отзыва.
        3. Отзыв появляется в списке отзывов фильма, а рейтинг фильма равен оценке.
        """,
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user

        with allure.step("Создание отзыва"):
            response = api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Проверка данных отзыва в ответе"):
            review = assert_model(response, Review)
            assert review.user_id == user_id
            assert review.text == REVIEW_PAYLOAD["text"]
            assert review.rating == REVIEW_PAYLOAD["rating"]

        with allure.step("Проверка отзыва в карточке фильма"):
            movie = assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert [(item.user_id, item.text) for item in movie.reviews] == [(user_id, REVIEW_PAYLOAD["text"])]
            assert movie.rating == REVIEW_PAYLOAD["rating"], "Рейтинг фильма должен равняться единственной оценке"

    @allure_test_details(
        story="Создание отзыва",
        title="Проверка ошибки создания отзыва без авторизации",
        description="Проверка, что неавторизованный запрос на создание отзыва получает 401 и отзыв не появляется.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_review_unauthorized(self, api_manager, created_movie: Movie):
        with allure.step("Создание отзыва без токена авторизации"):
            response = api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=401)
        assert_error_response(response, 401)
        assert _public_reviews(api_manager, created_movie.id) == []

    @allure_test_details(
        story="Создание отзыва",
        title="Проверка ошибки создания отзыва к несуществующему фильму",
        description="Проверка, что отзыв к фильму, которого нет в базе, отклоняется с ошибкой 404.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_review_for_non_existent_movie(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Создание отзыва к несуществующему фильму"):
            response = api_manager.movies_api.create_review(NON_EXISTENT_ID, REVIEW_PAYLOAD, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Создание отзыва",
        title="Проверка ошибки создания повторного отзыва",
        description="Проверка, что повторное создание отзыва возвращает ошибку 409 и не меняет первый отзыв.",
        severity=allure.severity_level.NORMAL,
    )
    def test_create_review_conflict(self, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Попытка создать повторный отзыв"):
            response = api_manager.movies_api.create_review(
                created_movie.id, {"rating": 1, "text": "Второй отзыв"}, expected_status=409
            )
        assert_error_response(response, 409)
        assert [review.text for review in _public_reviews(api_manager, created_movie.id)] == [REVIEW_PAYLOAD["text"]]

    @allure_test_details(
        story="Создание отзыва",
        title="Проверка валидации оценки в отзыве",
        description="Проверка, что оценка вне диапазона 1–5 отклоняется с ошибкой 400.",
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.parametrize("rating", [0, 6])
    @pytest.mark.xfail(reason="API принимает оценку вне диапазона 1–5 — нет валидации rating", strict=True)
    def test_create_review_with_rating_out_of_range(self, logged_in_user, created_movie: Movie, rating):
        api_manager, _ = logged_in_user
        with allure.step(f"Создание отзыва с оценкой {rating}"):
            response = api_manager.movies_api.create_review(
                created_movie.id, {"rating": rating, "text": "Оценка вне диапазона"}, expected_status=400
            )
        assert_error_response(response, 400)

    @allure_test_details(
        story="Редактирование отзыва",
        title="Проверка успешного редактирования отзыва",
        description="Проверка, что пользователь может изменить текст и оценку своего отзыва.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)
        updated_payload = {"rating": 3, "text": "Обновленный текст"}

        with allure.step("Редактирование отзыва"):
            response = api_manager.movies_api.edit_review(created_movie.id, updated_payload, expected_status=200)

        edited_review = assert_model(response, Review)
        assert edited_review.user_id == user_id
        assert edited_review.text == updated_payload["text"]
        assert edited_review.rating == updated_payload["rating"]

        with allure.step("Проверка, что в списке остался один обновлённый отзыв"):
            reviews = _public_reviews(api_manager, created_movie.id)
            assert [(review.text, review.rating) for review in reviews] == [(updated_payload["text"], 3)]

    @allure_test_details(
        story="Редактирование отзыва",
        title="Проверка ошибки редактирования несуществующего отзыва",
        description="Проверка, что редактирование отзыва, который пользователь не оставлял, возвращает 404.",
        severity=allure.severity_level.NORMAL,
    )
    def test_edit_missing_review(self, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        with allure.step("Редактирование отзыва, которого нет"):
            response = api_manager.movies_api.edit_review(created_movie.id, REVIEW_PAYLOAD, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Удаление отзыва",
        title="Проверка успешного удаления отзыва",
        description="Проверка, что пользователь может удалить свой отзыв и повторное удаление возвращает 404.",
        severity=allure.severity_level.NORMAL,
    )
    def test_delete_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Удаление отзыва"):
            response = api_manager.movies_api.delete_review(created_movie.id, expected_status=200)
        assert assert_model(response, Review).user_id == user_id

        with allure.step("Проверка, что отзыв исчез из списка"):
            assert _public_reviews(api_manager, created_movie.id) == []

        with allure.step("Повторное удаление отзыва"):
            repeated_response = api_manager.movies_api.delete_review(created_movie.id, expected_status=404)
        assert_error_response(repeated_response, 404)


@allure.epic("Отзывы")
@allure.feature("Модерация отзывов")
class TestReviewModeration:
    @allure_test_details(
        story="Модерация отзывов",
        title="Проверка скрытия и показа отзыва администратором",
        description="""
        Проверка, что скрытый администратором отзыв пропадает из публичного списка,
        а после показа возвращается.
        """,
        severity=allure.severity_level.NORMAL,
    )
    @pytest.mark.xfail(reason="PATCH /reviews/hide отвечает 200, но отзыв остаётся в публичном списке", strict=True)
    def test_hide_and_show_review(self, logged_in_user, guest_api_manager, admin_api_manager, created_movie: Movie):
        api_manager, user_id = logged_in_user
        api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Скрытие отзыва администратором"):
            hidden_review = admin_api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=200)
        assert assert_model(hidden_review, Review).user_id == user_id
        assert _public_reviews(guest_api_manager, created_movie.id) == [], "Скрытый отзыв не должен отдаваться гостю"

        with allure.step("Показ отзыва администратором"):
            shown_review = admin_api_manager.movies_api.show_review(created_movie.id, user_id, expected_status=200)
        assert assert_model(shown_review, Review).user_id == user_id
        assert [review.user_id for review in _public_reviews(guest_api_manager, created_movie.id)] == [user_id]

    @allure_test_details(
        story="Модерация отзывов",
        title="Проверка ошибки скрытия отзыва пользователем с ролью USER",
        description="Проверка, что пользователь без роли ADMIN получает 403 при попытке скрыть отзыв.",
        severity=allure.severity_level.NORMAL,
    )
    def test_hide_review_forbidden_for_user(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Попытка скрыть отзыв от имени обычного пользователя"):
            response = api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Модерация отзывов",
        title="Проверка ошибки скрытия несуществующего отзыва",
        description="Проверка, что скрытие отзыва, которого нет, возвращает 404.",
        severity=allure.severity_level.NORMAL,
    )
    def test_hide_missing_review(self, admin_api_manager, logged_in_user, created_movie: Movie):
        _, user_id = logged_in_user
        with allure.step("Скрытие отзыва пользователя, который не оставлял отзыв"):
            response = admin_api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=404)
        assert_error_response(response, 404)
