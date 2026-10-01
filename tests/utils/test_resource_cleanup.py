import logging

import pytest
import requests

from tests.models.response_models import ErrorResponse
from tests.utils.resource_cleanup import ResourceRegistry


def _error(status_code: int) -> ErrorResponse:
    return ErrorResponse.model_validate({"status_code": status_code, "message": "error"})


def test_cleanup_deletes_tracked_resources_in_reverse_order_once() -> None:
    deleted: list[int] = []
    registry: ResourceRegistry[int] = ResourceRegistry(owner="fixture", resource="movie", delete=deleted.append)
    registry.track(1)
    registry.track(2)
    registry.track(3)
    registry.mark_deleted(2)

    registry.cleanup()
    registry.cleanup()

    assert deleted == [3, 1]


def test_cleanup_treats_not_found_as_already_deleted(caplog: pytest.LogCaptureFixture) -> None:
    registry: ResourceRegistry[int] = ResourceRegistry(owner="fixture", resource="movie", delete=lambda _: _error(404))
    registry.track(7)

    with caplog.at_level(logging.INFO):
        registry.cleanup()

    assert any("[FIXTURE][CLEANUP_SKIP]" in message for message in caplog.messages)
    assert not any(record.levelno >= logging.ERROR for record in caplog.records)


def test_cleanup_reports_leaked_resource_as_error(caplog: pytest.LogCaptureFixture) -> None:
    registry: ResourceRegistry[int] = ResourceRegistry(owner="fixture", resource="movie", delete=lambda _: _error(401))
    registry.track(7)

    with caplog.at_level(logging.INFO):
        registry.cleanup()

    assert any(
        record.levelno == logging.ERROR
        and "[FIXTURE][CLEANUP_FAILED]" in record.getMessage()
        and "401" in record.getMessage()
        for record in caplog.records
    )


def test_cleanup_continues_after_network_failure() -> None:
    attempted: list[int] = []

    def delete(resource_id: int) -> None:
        attempted.append(resource_id)
        if resource_id == 2:
            raise requests.exceptions.ConnectionError("stand is unavailable")

    registry: ResourceRegistry[int] = ResourceRegistry(owner="fixture", resource="movie", delete=delete)
    registry.track(1)
    registry.track(2)

    registry.cleanup()

    assert attempted == [2, 1]
