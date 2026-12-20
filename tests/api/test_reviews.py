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
        story="Просмотр отзывов",
        title="Гость видит пустой список отзывов у нового фильма",
        description="Запрос без токена возвращает 200 и пустой массив.",
    )
    def test_get_reviews_of_new_movie(self, api_manager, created_movie: Movie):
        with allure.step("Запросить отзывы без токена"):
            assert _public_reviews(api_manager, created_movie.id) == []

    @allure_test_details(
        story="Публикация отзыва",
        title="Первый отзыв задаёт рейтинг фильма",
        description="API возвращает автора, текст и оценку. В карточке фильма появляется один отзыв, а рейтинг равен оценке автора.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_create_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user

        with allure.step("Оставить первый отзыв о фильме"):
            response = api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Сверить автора, текст и оценку"):
            review = assert_model(response, Review)
            assert review.user_id == user_id
            assert review.text == REVIEW_PAYLOAD["text"]
            assert review.rating == REVIEW_PAYLOAD["rating"]

        with allure.step("Проверить отзыв и рейтинг в карточке фильма"):
            movie = assert_model(
                api_manager.movies_api.get_movie_by_id(created_movie.id, expected_status=200), MovieWithReviews
            )
            assert [(item.user_id, item.text) for item in movie.reviews] == [(user_id, REVIEW_PAYLOAD["text"])]
            assert movie.rating == REVIEW_PAYLOAD["rating"], "Рейтинг фильма должен равняться единственной оценке"

    @allure_test_details(
        story="Публикация отзыва",
        title="Гость не может оставить отзыв",
        description="Без токена API возвращает 401. Список отзывов остаётся пустым.",
    )
    def test_create_review_unauthorized(self, api_manager, created_movie: Movie):
        with allure.step("Отправить отзыв без токена"):
            response = api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=401)
        assert_error_response(response, 401)
        with allure.step("Проверить, что список отзывов пуст"):
            assert _public_reviews(api_manager, created_movie.id) == []

    @allure_test_details(
        story="Публикация отзыва",
        title="API отклоняет отзыв о несуществующем фильме",
        description="Если в каталоге нет фильма с таким ID, API возвращает 404.",
    )
    def test_create_review_for_non_existent_movie(self, logged_in_user):
        api_manager, _ = logged_in_user
        with allure.step("Отправить отзыв о фильме с неизвестным ID"):
            response = api_manager.movies_api.create_review(NON_EXISTENT_ID, REVIEW_PAYLOAD, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Публикация отзыва",
        title="Автор не может оставить второй отзыв о том же фильме",
        description="API возвращает 409. В списке остаётся один отзыв с исходным текстом.",
    )
    def test_create_review_conflict(self, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        with allure.step("Оставить первый отзыв"):
            api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Отправить второй отзыв с другой оценкой"):
            response = api_manager.movies_api.create_review(
                created_movie.id, {"rating": 1, "text": "Второй отзыв"}, expected_status=409
            )
        assert_error_response(response, 409)
        with allure.step("Проверить, что сохранился только первый отзыв"):
            assert [review.text for review in _public_reviews(api_manager, created_movie.id)] == [
                REVIEW_PAYLOAD["text"]
            ]

    @allure_test_details(
        story="Оценка фильма",
        title="API отклоняет отзыв с оценкой {rating}",
        description="Оценка должна быть от 1 до 5. За пределами этого диапазона API возвращает 400.",
    )
    @pytest.mark.parametrize("rating", [0, 6])
    @pytest.mark.xfail(
        reason="API принимает оценку вне диапазона 1–5 — нет валидации rating", raises=AssertionError, strict=True
    )
    def test_create_review_with_rating_out_of_range(self, logged_in_user, created_movie: Movie, rating):
        api_manager, _ = logged_in_user
        with allure.step(f"Отправить отзыв с оценкой {rating}"):
            response = api_manager.movies_api.create_review(
                created_movie.id, {"rating": rating, "text": "Оценка вне диапазона"}, expected_status=400
            )
        assert_error_response(response, 400)

    @allure_test_details(
        story="Редактирование отзыва",
        title="Автор меняет текст и оценку своего отзыва",
        description="В списке остаётся один отзыв с новым текстом и оценкой 3.",
    )
    def test_edit_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оставить отзыв"):
            api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)
        updated_payload = {"rating": 3, "text": "Обновленный текст"}

        with allure.step("Изменить текст и оценку отзыва"):
            response = api_manager.movies_api.edit_review(created_movie.id, updated_payload, expected_status=200)

        with allure.step("Сверить автора, текст и оценку"):
            edited_review = assert_model(response, Review)
            assert edited_review.user_id == user_id
            assert edited_review.text == updated_payload["text"]
            assert edited_review.rating == updated_payload["rating"]

        with allure.step("Сверить текст и оценку в списке отзывов"):
            reviews = _public_reviews(api_manager, created_movie.id)
            assert [(review.text, review.rating) for review in reviews] == [(updated_payload["text"], 3)]

    @allure_test_details(
        story="Редактирование отзыва",
        title="API отклоняет изменение несуществующего отзыва",
        description="Если пользователь ещё не оставлял отзыв об этом фильме, API возвращает 404.",
    )
    def test_edit_missing_review(self, logged_in_user, created_movie: Movie):
        api_manager, _ = logged_in_user
        with allure.step("Изменить отзыв, которого нет у пользователя"):
            response = api_manager.movies_api.edit_review(created_movie.id, REVIEW_PAYLOAD, expected_status=404)
        assert_error_response(response, 404)

    @allure_test_details(
        story="Удаление отзыва",
        title="Автор удаляет свой отзыв",
        description="Отзыв исчезает из списка. Повторный запрос на удаление возвращает 404.",
    )
    def test_delete_review_success(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оставить отзыв"):
            api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Удалить свой отзыв"):
            response = api_manager.movies_api.delete_review(created_movie.id, expected_status=200)
        assert assert_model(response, Review).user_id == user_id

        with allure.step("Проверить, что список отзывов пуст"):
            assert _public_reviews(api_manager, created_movie.id) == []

        with allure.step("Повторно удалить тот же отзыв"):
            repeated_response = api_manager.movies_api.delete_review(created_movie.id, expected_status=404)
        assert_error_response(repeated_response, 404)


@allure.epic("Отзывы")
@allure.feature("Модерация отзывов")
class TestReviewModeration:
    @allure_test_details(
        story="Видимость отзыва",
        title="Администратор скрывает отзыв и возвращает его в публичный список",
        description="Гость не видит скрытый отзыв. После повторной публикации гость снова видит отзыв того же автора.",
    )
    @pytest.mark.xfail(
        reason="PATCH /reviews/hide отвечает 200, но отзыв остаётся в публичном списке",
        raises=AssertionError,
        strict=True,
    )
    def test_hide_and_show_review(self, logged_in_user, guest_api_manager, admin_api_manager, created_movie: Movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оставить отзыв"):
            api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Скрыть отзыв от имени администратора"):
            hidden_review = admin_api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=200)

        with allure.step("Проверить, что гость не видит скрытый отзыв"):
            assert assert_model(hidden_review, Review).user_id == user_id
            assert _public_reviews(guest_api_manager, created_movie.id) == [], (
                "Скрытый отзыв не должен отдаваться гостю"
            )

        with allure.step("Вернуть отзыв в публичный список"):
            shown_review = admin_api_manager.movies_api.show_review(created_movie.id, user_id, expected_status=200)

        with allure.step("Проверить, что гость снова видит отзыв"):
            assert assert_model(shown_review, Review).user_id == user_id
            assert [review.user_id for review in _public_reviews(guest_api_manager, created_movie.id)] == [user_id]

    @allure_test_details(
        story="Права доступа",
        title="Пользователь с ролью USER не может скрыть отзыв",
        description="Без прав администратора API возвращает 403 даже автору отзыва.",
    )
    def test_hide_review_forbidden_for_user(self, logged_in_user, created_movie: Movie):
        api_manager, user_id = logged_in_user
        with allure.step("Оставить отзыв"):
            api_manager.movies_api.create_review(created_movie.id, REVIEW_PAYLOAD, expected_status=201)

        with allure.step("Скрыть собственный отзыв с ролью USER"):
            response = api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=403)
        assert_error_response(response, 403)

    @allure_test_details(
        story="Видимость отзыва",
        title="API отклоняет скрытие несуществующего отзыва",
        description="Если указанный пользователь не оставлял отзыв об этом фильме, API возвращает 404.",
    )
    def test_hide_missing_review(self, admin_api_manager, logged_in_user, created_movie: Movie):
        _, user_id = logged_in_user
        with allure.step("Скрыть отзыв, которого нет у пользователя"):
            response = admin_api_manager.movies_api.hide_review(created_movie.id, user_id, expected_status=404)
        assert_error_response(response, 404)
