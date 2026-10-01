from tests.models.response_models import ErrorResponse


def assert_error_response(response: object, expected_status: int) -> ErrorResponse:
    """Check that a client call ended with the expected API error and return it for further checks.

    Error texts of the movies service differ between stand replicas, so tests rely on the
    status code and only inspect `message` where the wording is produced by request validation.
    """
    assert isinstance(response, ErrorResponse), f"Ожидался ErrorResponse, получен {type(response).__name__}"
    assert response.status_code == expected_status, (
        f"Ожидался статус {expected_status} в теле ошибки, получен {response.status_code}: {response.message_text}"
    )
    return response


def assert_model[ModelT](response: object, model: type[ModelT]) -> ModelT:
    """Narrow a client response to the expected success model."""
    assert isinstance(response, model), f"Ожидался {model.__name__}, получен {type(response).__name__}"
    return response
