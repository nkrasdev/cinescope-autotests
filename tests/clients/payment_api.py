import logging
from collections.abc import Mapping
from typing import Any

import requests
from pydantic import TypeAdapter

from tests.constants.endpoints import (
    PAYMENT_CREATE_ENDPOINT,
    PAYMENT_FIND_ALL_ENDPOINT,
    PAYMENT_USER_BY_ID_ENDPOINT,
    PAYMENT_USER_ENDPOINT,
)
from tests.models.payment_models import PaymentError, PaymentResponse, PaymentResult, PaymentsPage, PaymentStatus
from tests.models.response_models import ErrorResponse
from tests.request.custom_requester import CustomRequester
from tests.utils.logging_utils import log_event

type PaymentCreateResponse = PaymentResult | ErrorResponse
type PaymentsResponse = list[PaymentResponse] | ErrorResponse
type PaymentsListApiResponse = PaymentsPage | ErrorResponse

_PAYMENTS = TypeAdapter(list[PaymentResponse])


class PaymentAPI(CustomRequester):
    def create_payment(
        self,
        request_payload: Mapping[str, Any],
        expected_status: int | None = 201,
    ) -> PaymentCreateResponse:
        """Return PaymentResult only for 2xx; a rejected card comes back as PaymentError."""
        response = self.post(PAYMENT_CREATE_ENDPOINT, json=request_payload, expected_status=expected_status)
        if (
            response.status_code == requests.codes.bad_request
            and (payment_error := self._parse_rejected_payment(response)) is not None
        ):
            return payment_error
        return self.parse_response(
            response,
            PaymentResult.model_validate,
            domain="payment",
            action="create",
            movie_id=request_payload.get("movieId"),
        )

    def _parse_rejected_payment(self, response: requests.Response) -> PaymentError | None:
        try:
            response_payload = response.json()
        except ValueError:
            return None

        error_details = response_payload.get("error") if isinstance(response_payload, dict) else None
        payment_status = error_details.get("status") if isinstance(error_details, dict) else None
        if payment_status != PaymentStatus.INVALID_CARD:
            return None

        log_event(self.logger, "payment", "create_rejected", level=logging.WARNING, status=payment_status)
        return PaymentError.model_validate(
            {
                "status_code": response.status_code,
                "message": str(response_payload.get("message") or response.reason),
                "payment_status": payment_status,
            }
        )

    def get_current_user_payments(self, expected_status: int | None = 200) -> PaymentsResponse:
        response = self.get(PAYMENT_USER_ENDPOINT, expected_status=expected_status)
        return self.parse_response(response, _PAYMENTS.validate_python, domain="payment", action="list_current_user")

    def get_user_payments(self, user_id: str, expected_status: int | None = 200) -> PaymentsResponse:
        response = self.get(PAYMENT_USER_BY_ID_ENDPOINT.format(user_id=user_id), expected_status=expected_status)
        return self.parse_response(
            response, _PAYMENTS.validate_python, domain="payment", action="list_user", user_id=user_id
        )

    def get_all_payments(
        self,
        params: Mapping[str, Any] | None = None,
        expected_status: int | None = 200,
    ) -> PaymentsListApiResponse:
        response = self.get(PAYMENT_FIND_ALL_ENDPOINT, params=params, expected_status=expected_status)
        return self.parse_response(
            response, PaymentsPage.model_validate, domain="payment", action="list_all", params=params
        )
