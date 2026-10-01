import pytest

from tests.models.response_models import ErrorResponse, GenreResponse
from tests.utils.assertions import assert_error_response, assert_model


def _error(status_code: int) -> ErrorResponse:
    return ErrorResponse.model_validate({"status_code": status_code, "message": "error"})


def test_assert_error_response_returns_matching_error() -> None:
    error = _error(404)

    assert assert_error_response(error, 404) is error


@pytest.mark.parametrize("response", [GenreResponse(id=1, name="Драма"), _error(400)])
def test_assert_error_response_rejects_success_and_other_statuses(response: object) -> None:
    with pytest.raises(AssertionError):
        assert_error_response(response, 404)


def test_assert_model_narrows_or_fails() -> None:
    genre = GenreResponse(id=1, name="Драма")

    assert assert_model(genre, GenreResponse) is genre
    with pytest.raises(AssertionError, match="ErrorResponse"):
        assert_model(_error(500), GenreResponse)
