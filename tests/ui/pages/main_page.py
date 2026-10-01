from playwright.sync_api import Locator, Page

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.movie_cards import MORE_BUTTON, MovieCards


class MainPage(BasePage):
    path = "/"
    hydration_marker = MORE_BUTTON

    def __init__(self, page: Page):
        super().__init__(page)
        self.last_movies_title: Locator = page.get_by_role("heading", name="Последние фильмы")
        self.movies = MovieCards(page)
        self.show_more_link: Locator = page.get_by_role("link", name="Показать еще")
