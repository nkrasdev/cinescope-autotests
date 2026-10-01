from playwright.sync_api import Locator, Page, expect

from tests.ui.pages.base_page import BasePage

MORE_BUTTON = "[data-qa-id='more_button']"


class MovieCards:
    """Grid of movie cards shared by the main page and the catalogue."""

    def __init__(self, page: Page):
        self.page = page
        self.more_buttons: Locator = page.locator(MORE_BUTTON)
        # Cards carry no test id of their own: take the closest block that holds both a title and the button.
        self.cards: Locator = page.locator("xpath=//a[@data-qa-id='more_button']/ancestor::div[.//h3][1]")

    def card_by_title(self, title: str) -> Locator:
        return self.cards.filter(has=self.page.get_by_role("heading", name=title, exact=True))

    def expect_loaded(self) -> None:
        expect(self.cards.first).to_be_visible()

    def movie_ids(self) -> list[int]:
        self.expect_loaded()
        hrefs = self.more_buttons.evaluate_all("links => links.map((link) => link.getAttribute('href'))")
        return [BasePage.extract_movie_id_from_href(href) for href in hrefs]

    def titles(self) -> list[str]:
        self.expect_loaded()
        return self.cards.get_by_role("heading").all_inner_texts()

    def open_details(self, card: Locator) -> None:
        card.locator(MORE_BUTTON).click()
