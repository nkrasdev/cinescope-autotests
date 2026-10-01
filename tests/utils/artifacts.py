import logging
import re
from pathlib import Path
from typing import Protocol

from tests.utils.logging_utils import log_event

LOGGER = logging.getLogger(__name__)
SCREENSHOTS_DIR = Path("logs/screenshots")
_UNSAFE_FILENAME_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")


class SupportsScreenshot(Protocol):
    def screenshot(self, *, path: str, full_page: bool) -> bytes: ...


def screenshot_path_for(nodeid: str, directory: Path = SCREENSHOTS_DIR) -> Path:
    """Build a file name that is unique per test, including parametrized and same-named ones."""
    return directory / f"{_UNSAFE_FILENAME_CHARACTERS.sub('_', nodeid).strip('_')}.png"


def capture_failure_screenshot(page: SupportsScreenshot, nodeid: str, directory: Path = SCREENSHOTS_DIR) -> Path | None:
    """Save a screenshot of a failed UI test; never raise, so the original failure stays visible."""
    screenshot_path = screenshot_path_for(nodeid, directory)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_path), full_page=True)
    except Exception as error:  # a closed page or crashed browser must not mask the test failure
        log_event(
            LOGGER,
            "artifact",
            "screenshot_failed",
            level=logging.WARNING,
            nodeid=nodeid,
            error_type=type(error).__name__,
        )
        return None

    log_event(LOGGER, "artifact", "saved", nodeid=nodeid, artifact_type="screenshot", path=str(screenshot_path))
    return screenshot_path
