from unittest.mock import Mock, patch

from tests.clients.payment_api import PaymentAPI
from tests.models.payment_models import PaymentError, PaymentResult, PaymentStatus
from tests.models.response_models import ErrorResponse


def _payment_api() -> PaymentAPI:
    session = Mock()
    session.headers = {}
    return PaymentAPI(session=session, base_url="https://payment.example.test")


def test_create_payment_returns_result_for_created_payment() -> None:
    payment_api = _payment_api()
    response = Mock(ok=True, status_code=201)
    response.json.return_value = {"status": "SUCCESS"}

    with patch.object(payment_api, "post", return_value=response):
        result = payment_api.create_payment({"movieId": 1})

    assert result == PaymentResult(status=PaymentStatus.SUCCESS)


def test_create_payment_reports_rejected_card_as_payment_error() -> None:
    payment_api = _payment_api()
    response = Mock(ok=False, status_code=400, reason="Bad Request")
    response.json.return_value = {"message": "Неверная карта", "error": {"status": "INVALID_CARD"}}

    with patch.object(payment_api, "post", return_value=response):
        result = payment_api.create_payment({"movieId": 1}, expected_status=None)

    assert isinstance(result, PaymentError)
    assert result.status_code == 400
    assert result.message == "Неверная карта"
    assert result.payment_status is PaymentStatus.INVALID_CARD


def test_create_payment_never_reports_failed_request_as_successful_payment() -> None:
    payment_api = _payment_api()
    response = Mock(ok=False, status_code=500, reason="Internal Server Error", text='{"status": "SUCCESS"}')
    response.json.return_value = {"status": "SUCCESS"}

    with patch.object(payment_api, "post", return_value=response):
        result = payment_api.create_payment({"movieId": 1}, expected_status=None)

    assert isinstance(result, ErrorResponse)
    assert not isinstance(result, PaymentResult)
    assert result.status_code == 500
