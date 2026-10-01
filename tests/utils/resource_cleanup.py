import logging
from collections.abc import Callable

import requests
from pydantic import ValidationError

from tests.models.response_models import ErrorResponse
from tests.utils.logging_utils import log_event

LOGGER = logging.getLogger(__name__)
HTTP_NOT_FOUND = 404


class ResourceRegistry[ResourceIdT]:
    """Remember resources created by a fixture and delete the ones the test left behind.

    `delete` must not assert on the status code: a 404 means the scenario already removed
    the resource, anything else is a leak on the shared stand and is logged as an error.
    """

    def __init__(self, *, owner: str, resource: str, delete: Callable[[ResourceIdT], object]) -> None:
        self._owner = owner
        self._resource = resource
        self._delete = delete
        self._resource_ids: list[ResourceIdT] = []

    def track(self, resource_id: ResourceIdT) -> None:
        self._resource_ids.append(resource_id)

    def mark_deleted(self, resource_id: ResourceIdT) -> None:
        """Stop tracking a resource that was deleted by the scenario itself."""
        if resource_id in self._resource_ids:
            self._resource_ids.remove(resource_id)

    def cleanup(self) -> None:
        for resource_id in reversed(self._resource_ids):
            try:
                response = self._delete(resource_id)
            except (requests.RequestException, ValidationError, ValueError) as error:
                self._log("cleanup_failed", logging.ERROR, resource_id, error_type=type(error).__name__)
                continue

            if not isinstance(response, ErrorResponse):
                continue
            if response.status_code == HTTP_NOT_FOUND:
                self._log("cleanup_skip", logging.INFO, resource_id, reason="already_deleted")
            else:
                self._log("cleanup_failed", logging.ERROR, resource_id, status_code=response.status_code)
        self._resource_ids.clear()

    def _log(self, action: str, level: int, resource_id: ResourceIdT, **context: object) -> None:
        log_event(
            LOGGER,
            "fixture",
            action,
            level=level,
            fixture=self._owner,
            resource=self._resource,
            resource_id=resource_id,
            **context,
        )
