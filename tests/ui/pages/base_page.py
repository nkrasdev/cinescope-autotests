import re

from playwright.sync_api import Locator, Page, expect

from tests.constants.endpoints import BASE_UI_URL
from tests.constants.timeouts import HYDRATION_TIMEOUT_MS

# Pages are server-rendered: the markup is clickable before React attaches its handlers, and a form
# submitted in that window falls back to a native GET with the field values in the query string.
_IS_HYDRATED = """
(selector) => {
    const element = document.querySelector(selector);
    return !!element && Object.keys(element).some((key) => key.startsWith('__reactProps'));
}
"""


class BasePage:
    path = "/"
    # CSS selector of an element the page cannot be used without; `open` waits until React owns it.
    hydration_marker = "header a"

    def __init__(self, page: Page):
        self.page = page
        self.base_url = BASE_UI_URL.rstrip("/")
        self.header_login_button: Locator = self.by_qa("login_page_button")
        self.header_profile_button: Locator = self.by_qa("profile_page_button")
        self.header_all_movies_link: Locator = page.get_by_role("banner").get_by_role("link", name="Все фильмы")

    def by_qa(self, qa_id: str) -> Locator:
        return self.page.locator(f"[data-qa-id='{qa_id}']")

    def build_url(self, path: str = "") -> str:
        normalized_path = path if path.startswith("/") else f"/{path}"
        return f"{self.base_url}{normalized_path}"

    def open_path(self, path: str) -> None:
        self.page.goto(self.build_url(path), wait_until="domcontentloaded")
        self.wait_until_interactive()

    def open(self) -> None:
        self.open_path(self.path)

    def wait_until_interactive(self) -> None:
        self.page.wait_for_function(_IS_HYDRATED, arg=self.hydration_marker, timeout=HYDRATION_TIMEOUT_MS)

    def expect_path(self, path: str) -> None:
        """Assert the current URL path, ignoring the query string."""
        expect(self.page).to_have_url(re.compile(rf"^{re.escape(self.build_url(path))}/?(\?.*)?$"))

    def expect_toast(self, text: str) -> None:
        expect(self.page.get_by_role("status").filter(has_text=text)).to_be_visible()

    def expect_guest_header(self) -> None:
        expect(self.header_login_button).to_be_visible()
        expect(self.header_profile_button).to_be_hidden()

    def expect_authorized_header(self) -> None:
        expect(self.header_profile_button).to_be_visible()
        expect(self.header_login_button).to_be_hidden()

    @staticmethod
    def extract_movie_id_from_href(href: str) -> int:
        match = re.search(r"/movies/(\d+)", href)
        if not match:
            raise ValueError(f"Could not extract movie ID from href: {href}")
        return int(match.group(1))
