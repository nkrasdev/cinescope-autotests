import allure
import pytest
from playwright.sync_api import Page, expect

from tests.constants.endpoints import NON_EXISTENT_ID
from tests.models.movie_models import Movie, Review
from tests.models.request_models import UserCreate
from tests.ui.pages.movie_details_page import MovieDetailsPage, is_payment_url_for_movie
from tests.utils.decorators import allure_test_details

REVIEW_TEXT = "Отзыв, оставленный UI-автотестом"


@pytest.mark.ui
@allure.epic("Фильмы")
@allure.feature("Страница фильма")
class TestMovieDetailsPage:
    @allure_test_details(
        story="Данные фильма",
        title="Страница фильма показывает данные из каталога",
        description="Название, описание, жанр и цена билета совпадают с данными созданного фильма. Начальный рейтинг равен нулю.",
        severity=allure.severity_level.CRITICAL,
    )
    @pytest.mark.smoke
    def test_movie_details_content(self, page: Page, created_movie: Movie):
        with allure.step("Открыть страницу опубликованного фильма"):
            details_page = MovieDetailsPage(page)
            details_page.open_movie(created_movie.id)

        with allure.step("Сверить данные фильма, рейтинг и цену билета"):
            expect(details_page.movie_title).to_have_text(created_movie.name)
            expect(details_page.movie_description).to_have_text(created_movie.description)
            expect(details_page.movie_genre).to_have_text(f"Жанр: {created_movie.genre.name}")
            details_page.expect_rating(0)
            expect(details_page.buy_ticket_button).to_contain_text("Купить билет")
            expect(details_page.buy_ticket_button).to_contain_text(f"{created_movie.price} руб.")

    @allure_test_details(
        story="Отзывы",
        title="Гость видит сообщение об отсутствии отзывов",
        description="У нового фильма нет отзывов. Поле ввода и кнопка отправки скрыты от гостя.",
    )
    def test_guest_sees_empty_reviews_without_form(self, page: Page, created_movie: Movie):
        with allure.step("Открыть страницу нового фильма без входа"):
            details_page = MovieDetailsPage(page)
            details_page.open_movie(created_movie.id)

        with allure.step("Проверить сообщение и отсутствие формы отзыва"):
            expect(details_page.reviews_title).to_be_visible()
            expect(details_page.no_reviews_message).to_be_visible()
            expect(details_page.review_input).to_be_hidden()
            expect(details_page.review_submit_button).to_be_hidden()

    @allure_test_details(
        story="Отзывы",
        title="Гость видит опубликованный отзыв и оценку автора",
        description="На странице видны автор, текст и оценка из API. Рейтинг фильма равен единственной оценке.",
    )
    def test_guest_sees_existing_review(self, page: Page, logged_in_user, registered_user: UserCreate, created_movie):
        api_manager, _ = logged_in_user
        with allure.step("Опубликовать отзыв через API"):
            api_manager.movies_api.create_review(
                created_movie.id, {"rating": 4, "text": REVIEW_TEXT}, expected_status=201
            )

        with allure.step("Открыть страницу фильма без входа"):
            details_page = MovieDetailsPage(page)
            details_page.open_movie(created_movie.id)

        with allure.step("Сверить автора, текст, оценку и рейтинг фильма"):
            details_page.expect_review(author=registered_user.full_name, text=REVIEW_TEXT, rating=4)
            details_page.expect_rating(4)
            expect(details_page.no_reviews_message).to_be_hidden()

    @allure_test_details(
        story="Отзывы",
        title="Пользователь публикует отзыв и меняет рейтинг фильма",
        description="После отправки видны уведомление, отзыв и рейтинг 3 из 5. API возвращает тот же текст и оценку.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_user_creates_review(
        self, logged_in_page: Page, registered_user: UserCreate, guest_api_manager, created_movie: Movie
    ):
        with allure.step("Открыть страницу фильма"):
            details_page = MovieDetailsPage(logged_in_page)
            details_page.open_movie(created_movie.id)

        with allure.step("Отправить отзыв с оценкой 3"):
            details_page.write_review(REVIEW_TEXT, rating=3)

        with allure.step("Проверить уведомление, отзыв и рейтинг на странице"):
            details_page.expect_toast(MovieDetailsPage.REVIEW_CREATED_TOAST)
            details_page.expect_review(author=registered_user.full_name, text=REVIEW_TEXT, rating=3)
            details_page.expect_rating(3)
            expect(details_page.review_input).to_be_hidden()
            expect(details_page.review_actions_button).to_be_visible()

        with allure.step("Сверить текст и оценку через API"):
            reviews = guest_api_manager.movies_api.get_reviews(created_movie.id, expected_status=200)
            assert isinstance(reviews, list)
            assert [(review.text, review.rating) for review in reviews if isinstance(review, Review)] == [
                (REVIEW_TEXT, 3)
            ]

    @allure_test_details(
        story="Отзывы",
        title="Форма отклоняет отзыв без текста",
        description="Пользователь видит сообщение об ошибке. На странице и в API список отзывов остаётся пустым.",
    )
    def test_empty_review_is_rejected(self, logged_in_page: Page, guest_api_manager, created_movie: Movie):
        with allure.step("Отправить отзыв без текста"):
            details_page = MovieDetailsPage(logged_in_page)
            details_page.open_movie(created_movie.id)

            details_page.review_submit_button.click()

        with allure.step("Проверить сообщение об ошибке и список отзывов"):
            details_page.expect_toast(MovieDetailsPage.EMPTY_REVIEW_TOAST)
            expect(details_page.no_reviews_message).to_be_visible()

        with allure.step("Проверить через API, что отзыв не создан"):
            assert guest_api_manager.movies_api.get_reviews(created_movie.id, expected_status=200) == []

    @allure_test_details(
        story="Отзывы",
        title="После удаления отзыва автор может написать новый",
        description="Отзыв исчезает со страницы и из ответа API. Поле ввода снова доступно.",
    )
    def test_user_deletes_own_review(self, logged_in_page: Page, guest_api_manager, created_movie: Movie):
        with allure.step("Открыть страницу фильма и опубликовать отзыв"):
            details_page = MovieDetailsPage(logged_in_page)
            details_page.open_movie(created_movie.id)
            details_page.write_review(REVIEW_TEXT)
            details_page.expect_toast(MovieDetailsPage.REVIEW_CREATED_TOAST)

        with allure.step("Удалить свой отзыв"):
            details_page.delete_own_review()

        with allure.step("Проверить уведомление и доступность формы"):
            details_page.expect_toast(MovieDetailsPage.REVIEW_DELETED_TOAST)
            expect(details_page.no_reviews_message).to_be_visible()
            expect(details_page.review_input).to_be_visible()

        with allure.step("Проверить через API, что отзыв удалён"):
            assert guest_api_manager.movies_api.get_reviews(created_movie.id, expected_status=200) == []

    @allure_test_details(
        story="Покупка билета",
        title="Кнопка «Купить билет» открывает оплату выбранного фильма",
        description="После входа в аккаунт пользователь видит заголовок «Покупка билета» и ID фильма в адресе страницы.",
        severity=allure.severity_level.CRITICAL,
    )
    def test_buy_ticket_button_redirects_to_payment_page(self, logged_in_page: Page, created_movie: Movie):
        with allure.step("Открыть страницу фильма и нажать «Купить билет»"):
            details_page = MovieDetailsPage(logged_in_page)
            details_page.open_movie(created_movie.id)

            details_page.buy_ticket(created_movie.id)

        with allure.step("Проверить адрес страницы оплаты и заголовок"):
            assert is_payment_url_for_movie(logged_in_page.url, created_movie.id)
            expect(logged_in_page.get_by_role("heading", name="Покупка билета")).to_be_visible()

    @allure_test_details(
        story="Данные фильма",
        title="Для несуществующего фильма открывается страница 404",
        description="При переходе по неизвестному ID браузер показывает 404 без сообщения «Application error».",
    )
    @pytest.mark.xfail(
        reason="Страница /movies/{id} для несуществующего фильма падает с «Application error» вместо 404",
        raises=AssertionError,
        strict=True,
    )
    def test_non_existent_movie_page(self, page: Page):
        with allure.step("Открыть страницу фильма с неизвестным ID"):
            page.goto(MovieDetailsPage(page).build_url(f"/movies/{NON_EXISTENT_ID}"), wait_until="domcontentloaded")

        with allure.step("Проверить код 404 на странице и отсутствие ошибки приложения"):
            expect(page.get_by_text("Application error")).to_have_count(0)
            expect(page.get_by_text("404")).to_be_visible()
