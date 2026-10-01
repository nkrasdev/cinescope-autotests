import re

from playwright.sync_api import Locator, Page, Response, expect

from tests.ui.pages.base_page import BasePage
from tests.ui.pages.movie_cards import MovieCards


def _is_movie_list_refresh(response: Response) -> bool:
    """The catalogue is rendered on the server: every filter change re-requests it as an RSC payload."""
    return "/movies?" in response.url and "_rsc=" in response.url


class MoviesPage(BasePage):
    path = "/movies"
    hydration_marker = "[role='combobox']"

    ALL_OPTION = "Все"
    SORT_NEWEST = "Новые"
    SORT_OLDEST = "Старые"

    def __init__(self, page: Page):
        super().__init__(page)
        comboboxes = page.get_by_role("combobox")
        self.location_filter: Locator = comboboxes.filter(has=self.by_qa("movies_filter_location_select"))
        self.sort_select: Locator = comboboxes.filter(has=self.by_qa("movies_filter_created_at_select"))
        # The genre filter is the only combobox the frontend left without a test id.
        self.genre_filter: Locator = page.locator("[role='combobox']:not(:has([data-qa-id]))")
        self.movies = MovieCards(page)
        self.pagination: Locator = page.get_by_role("navigation", name="pagination")
        # Pagination arrows are named by aria-label; their visible text is «Вперёд» / «Назад».
        self.next_page_link: Locator = self.pagination.get_by_role("link", name="Go to next page")
        self.previous_page_link: Locator = self.pagination.get_by_role("link", name="Go to previous page")
        self.current_page_link: Locator = self.pagination.locator("a[aria-current='page']")

    def _choose(self, combobox: Locator, option: str) -> None:
        combobox.click()
        with self.page.expect_response(_is_movie_list_refresh):
            self.page.get_by_role("option", name=option, exact=True).click()
        expect(combobox).to_have_text(option)

    def filter_by_location(self, location: str) -> None:
        self._choose(self.location_filter, location)

    def filter_by_genre(self, genre_name: str) -> None:
        self._choose(self.genre_filter, genre_name)

    def sort_by(self, option: str) -> None:
        self._choose(self.sort_select, option)

    def go_to_next_page(self) -> None:
        with self.page.expect_response(_is_movie_list_refresh):
            self.next_page_link.click()

    def expect_query_parameter(self, name: str, value: str) -> None:
        expect(self.page).to_have_url(re.compile(rf"[?&]{re.escape(name)}={re.escape(value)}(&|$)"))
