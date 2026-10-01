import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Locator, Page, expect

from tests.ui.pages.base_page import BasePage


def is_payment_url_for_movie(url: str, movie_id: int) -> bool:
    parsed_url = urlparse(url)
    path_matches = parsed_url.path.rstrip("/").endswith("/payment")
    query_movie_ids = parse_qs(parsed_url.query).get("movieId", [])
    return path_matches and str(movie_id) in query_movie_ids


# The frontend spells «Рейтинг» with a decomposed «й» (и + U+0306); accept both forms of the letter.
RATING_LABEL = r"Ре(?:й|и\u0306)тинг:"


class MovieDetailsPage(BasePage):
    hydration_marker = "[data-qa-id='movie_buy_ticket_button']"

    NO_REVIEWS_MESSAGE = "Отзывов нет. Оставьте отзыв первым!"
    REVIEW_CREATED_TOAST = "Отзыв успешно создан"
    REVIEW_UPDATED_TOAST = "Отзыв успешно обновлен"
    REVIEW_DELETED_TOAST = "Отзыв успешно удален"
    EMPTY_REVIEW_TOAST = "Поле отзыва обязательно к заполнению"

    def __init__(self, page: Page):
        super().__init__(page)
        main = page.get_by_role("main")
        self.movie_title: Locator = main.get_by_role("heading", level=2).first
        self.movie_description: Locator = main.locator("h2 + p").first
        self.movie_genre: Locator = main.get_by_text(re.compile(r"^Жанр:"))
        self.movie_rating: Locator = (
            main.get_by_role("heading", level=3).filter(has_text=re.compile(RATING_LABEL)).first
        )
        self.buy_ticket_button: Locator = self.by_qa("movie_buy_ticket_button")

        self.reviews_title: Locator = main.get_by_role("heading", name="Отзывы:")
        # `has` is resolved relative to the candidate block, so the heading must not be anchored to <main>.
        self.reviews_section: Locator = main.locator("div").filter(has=page.get_by_role("heading", name="Отзывы:")).last
        self.no_reviews_message: Locator = main.get_by_text(self.NO_REVIEWS_MESSAGE)
        self.review_input: Locator = self.by_qa("movie_review_input")
        self.review_rating_select: Locator = page.get_by_role("combobox").filter(has=self.by_qa("movie_rating_select"))
        self.review_submit_button: Locator = self.by_qa("movie_review_submit_button")
        self.review_actions_button: Locator = self.by_qa("movie_review_actions_button")
        self.review_edit_action: Locator = self.by_qa("movie_review_action_edit_button")
        self.review_delete_action: Locator = self.by_qa("movie_review_action_delete_button")

    def open_movie(self, movie_id: int) -> None:
        self.open_path(f"/movies/{movie_id}")

    def expect_rating(self, rating: int) -> None:
        expect(self.movie_rating).to_have_text(re.compile(rf"{RATING_LABEL}\s*{rating}/5"))

    def expect_review(self, *, author: str, text: str, rating: int) -> None:
        expect(self.reviews_section).to_contain_text(author)
        expect(self.reviews_section).to_contain_text(text)
        expect(self.reviews_section).to_contain_text(re.compile(rf"{RATING_LABEL}\s*{rating}/5"))

    def write_review(self, text: str, rating: int | None = None) -> None:
        self.review_input.fill(text)
        if rating is not None:
            self.review_rating_select.click()
            self.page.get_by_role("option", name=str(rating), exact=True).click()
        self.review_submit_button.click()

    def delete_own_review(self) -> None:
        self.review_actions_button.click()
        self.review_delete_action.click()

    def start_editing_own_review(self) -> None:
        self.review_actions_button.click()
        self.review_edit_action.click()

    def buy_ticket(self, movie_id: int) -> None:
        expect(self.buy_ticket_button).to_have_attribute("href", f"/payment?movieId={movie_id}")
        self.buy_ticket_button.click()
        self.page.wait_for_url(lambda url: is_payment_url_for_movie(url, movie_id))
