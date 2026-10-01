from pathlib import Path

import pytest

from tests.utils.artifacts import capture_failure_screenshot, screenshot_path_for


class _FakePage:
    def __init__(self, error: Exception | None = None) -> None:
        self._error = error

    def screenshot(self, *, path: str, full_page: bool) -> bytes:
        if self._error is not None:
            raise self._error
        Path(path).write_bytes(b"png")
        return b"png"


def test_screenshot_path_is_unique_per_test_and_filesystem_safe(tmp_path: Path) -> None:
    first = screenshot_path_for("tests/ui/test_a.py::TestA::test_same[chromium]", tmp_path)
    second = screenshot_path_for("tests/ui/test_b.py::TestB::test_same[chromium]", tmp_path)

    assert first != second
    assert first.parent == tmp_path
    assert not set(first.name) & set('/\\:[]"')


def test_capture_failure_screenshot_saves_file(tmp_path: Path) -> None:
    screenshot_path = capture_failure_screenshot(_FakePage(), "tests/ui/test_a.py::test_one", tmp_path / "nested")

    assert screenshot_path is not None
    assert screenshot_path.read_bytes() == b"png"


@pytest.mark.parametrize("error", [RuntimeError("Target page has been closed"), TimeoutError("screenshot timeout")])
def test_screenshot_failure_does_not_replace_test_failure(error: Exception, tmp_path: Path) -> None:
    assert capture_failure_screenshot(_FakePage(error), "tests/ui/test_a.py::test_one", tmp_path) is None
