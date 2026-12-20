import json
import logging
import os
import time
from collections.abc import Callable, Mapping
from contextlib import suppress
from typing import Any
from urllib.parse import urlsplit

import allure
import requests
from pydantic import ValidationError

from tests.models.response_models import ErrorResponse
from tests.request.reporting import attach_request, attach_response
from tests.utils.logging_utils import log_event
from tests.utils.sensitive_data import redact_data, redact_header_value, sanitize_body, sanitize_url

HTTP_OK = 200
HTTP_REDIRECT = 300


class CustomRequester:
    BASE_HEADERS = {"Content-Type": "application/json", "Accept": "application/json"}
    DEFAULT_TIMEOUT_SECONDS = 30
    RETRYABLE_EXCEPTIONS = (requests.exceptions.Timeout, requests.exceptions.ConnectionError)
    RETRYABLE_METHODS = frozenset({"DELETE", "GET", "HEAD", "OPTIONS", "PUT"})
    GATEWAY_ERROR_STATUSES = frozenset({502, 503, 504})
    MAX_REQUEST_ATTEMPTS = 2
    RETRY_DELAY_SECONDS = 1.0
    SLEEP_FN = staticmethod(time.sleep)

    def __init__(self, session: requests.Session, base_url: str):
        self.session = session
        self.base_url = base_url.rstrip("/")
        self.session.headers.update(self.BASE_HEADERS)
        self.logger = logging.getLogger(self.__class__.__name__)

    def _build_url(self, endpoint: str) -> str:
        normalized_endpoint = endpoint if endpoint.startswith("/") else f"/{endpoint}"
        return f"{self.base_url}{normalized_endpoint}"

    def _send_request(
        self,
        method: str,
        endpoint: str,
        params: Mapping[str, Any] | None = None,
        data: Any = None,
        json_data: Any = None,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        url = self._build_url(endpoint)
        reporting_url = sanitize_url(url)

        request_options.setdefault("timeout", self.DEFAULT_TIMEOUT_SECONDS)
        if params is not None:
            request_options["params"] = params
        if data is not None:
            request_options["data"] = data
        if json_data is not None:
            request_options["json"] = json_data

        step_name = f"Отправить {method} {urlsplit(reporting_url).path}"
        with allure.step(step_name):
            attach_request(method, url, params, data, json_data)

            response = self._request_with_retries(method.upper(), url, reporting_url, request_options)
            attach_response(response)
            self.log_request_and_response(response)
            self._assert_expected_status(response, expected_status)

            return response

    def _request_with_retries(
        self,
        method: str,
        url: str,
        reporting_url: str,
        request_options: dict[str, Any],
    ) -> requests.Response:
        # A gateway failure does not tell us whether the server already applied a write.
        attempts = self.MAX_REQUEST_ATTEMPTS if method in self.RETRYABLE_METHODS else 1
        for attempt in range(1, attempts + 1):
            is_last_attempt = attempt == attempts
            try:
                response = self.session.request(method, url, **request_options)
            except self.RETRYABLE_EXCEPTIONS as exc:
                if is_last_attempt:
                    raise
                retry_reason = type(exc).__name__
            else:
                if is_last_attempt or response.status_code not in self.GATEWAY_ERROR_STATUSES:
                    return response
                retry_reason = f"HTTP {response.status_code}"

            log_event(
                self.logger,
                "http",
                "retry",
                level=logging.WARNING,
                method=method,
                url=reporting_url,
                error_type=retry_reason,
                attempt=attempt + 1,
                max_attempts=attempts,
                delay_sec=self.RETRY_DELAY_SECONDS,
            )
            self.SLEEP_FN(self.RETRY_DELAY_SECONDS)

        raise RuntimeError(f"Не удалось выполнить запрос {method} {reporting_url}")

    def get(
        self,
        endpoint: str,
        params: Mapping[str, Any] | None = None,
        *,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        return self._send_request("GET", endpoint, params=params, expected_status=expected_status, **request_options)

    def post(
        self,
        endpoint: str,
        data: Any = None,
        json: Any = None,
        *,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        return self._send_request(
            "POST", endpoint, data=data, json_data=json, expected_status=expected_status, **request_options
        )

    def patch(
        self,
        endpoint: str,
        data: Any = None,
        json: Any = None,
        *,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        return self._send_request(
            "PATCH", endpoint, data=data, json_data=json, expected_status=expected_status, **request_options
        )

    def put(
        self,
        endpoint: str,
        data: Any = None,
        json: Any = None,
        *,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        return self._send_request(
            "PUT", endpoint, data=data, json_data=json, expected_status=expected_status, **request_options
        )

    def delete(
        self,
        endpoint: str,
        data: Any = None,
        json: Any = None,
        *,
        expected_status: int | None = None,
        **request_options: Any,
    ) -> requests.Response:
        return self._send_request(
            "DELETE", endpoint, data=data, json_data=json, expected_status=expected_status, **request_options
        )

    def _assert_expected_status(self, response: requests.Response, expected_status: int | None) -> None:
        if expected_status is None or response.status_code == expected_status:
            return

        safe_response_body = sanitize_body(response.text)
        raise AssertionError(
            f"Ожидался HTTP {expected_status}, получен HTTP {response.status_code}. "
            f"Ответ сервера — {self._truncate_payload(safe_response_body)}"
        )

    @staticmethod
    def parse_error_response(response: requests.Response) -> ErrorResponse:
        try:
            payload = response.json()
        except ValueError:
            message = response.text.strip() or response.reason or "Request failed with non-JSON response."
            return ErrorResponse.model_validate({"status_code": response.status_code, "message": message})

        if isinstance(payload, dict):
            normalized_payload = dict(payload)
            normalized_payload.setdefault("statusCode", response.status_code)
            normalized_payload.setdefault("message", response.reason or "Request failed.")
            try:
                return ErrorResponse.model_validate(normalized_payload)
            except ValidationError:
                return ErrorResponse.model_validate(
                    {
                        "status_code": response.status_code,
                        "message": response.text or str(normalized_payload),
                    }
                )

        return ErrorResponse.model_validate({"status_code": response.status_code, "message": str(payload)})

    def parse_response[ParsedT](
        self,
        response: requests.Response,
        parse: Callable[[Any], ParsedT],
        *,
        domain: str,
        action: str,
        **context: Any,
    ) -> ParsedT | ErrorResponse:
        """Validate a 2xx body with `parse`; turn any other response into ErrorResponse."""
        if not HTTP_OK <= response.status_code < HTTP_REDIRECT:
            return self.parse_and_log_error(
                response, domain=domain, action=f"{action}_failed", level=logging.WARNING, **context
            )
        parsed = parse(response.json())
        log_event(self.logger, domain, f"{action}_success", **context)
        return parsed

    def parse_and_log_error(
        self,
        response: requests.Response,
        *,
        domain: str,
        action: str,
        level: int = logging.ERROR,
        **context: Any,
    ) -> ErrorResponse:
        error = self.parse_error_response(response)
        log_context: dict[str, Any] = {"status_code": error.status_code, "error": error.message}
        log_context.update(context)
        log_event(self.logger, domain, action, level=level, **log_context)
        return error

    @staticmethod
    def _truncate_payload(payload: str, max_length: int = 4000) -> str:
        if len(payload) <= max_length:
            return payload
        return f"{payload[:max_length]}... <truncated {len(payload) - max_length} chars>"

    @staticmethod
    def _escape_single_quotes(value: str) -> str:
        return value.replace("'", "'\"'\"'")

    def log_request_and_response(self, response: requests.Response) -> None:
        try:
            request = response.request
            headers_list: list[str] = []
            for header, value in request.headers.items():
                headers_list.append(f"-H '{header}: {redact_header_value(header, value)}'")
            headers_str = " \\\n".join(headers_list)
            full_test_name = f"pytest {os.environ.get('PYTEST_CURRENT_TEST', '').replace(' (call)', '')}"
            sanitized_url = sanitize_url(request.url or "")

            body = ""
            if hasattr(request, "body") and request.body is not None:
                raw_body = request.body.decode("utf-8") if isinstance(request.body, bytes) else str(request.body)
                if raw_body and raw_body != "{}":
                    sanitized_body = sanitize_body(raw_body)
                    escaped_body = self._escape_single_quotes(self._truncate_payload(sanitized_body))
                    body = f"-d '{escaped_body}' \n"

            log_event(
                self.logger,
                "http",
                "request",
                method=request.method,
                url=sanitized_url,
                test=full_test_name,
            )
            self.logger.info(
                "curl -X %s '%s' \\\n%s \\\n%s",
                request.method,
                sanitized_url,
                headers_str,
                body,
            )

            response_data = sanitize_body(response.text)
            with suppress(json.JSONDecodeError):
                response_data = json.dumps(redact_data(json.loads(response.text)), indent=4, ensure_ascii=False)
            response_data = self._truncate_payload(response_data)

            log_event(
                self.logger,
                "http",
                "response",
                level=logging.WARNING if not response.ok else logging.INFO,
                method=request.method,
                url=sanitized_url,
                status_code=response.status_code,
                ok=response.ok,
            )
            self.logger.info("response_body=%s", response_data)
        except Exception as exc:
            log_event(
                self.logger,
                "http",
                "logging_failed",
                level=logging.ERROR,
                error_type=type(exc).__name__,
                error=str(exc),
            )
