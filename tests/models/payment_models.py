from datetime import datetime
from enum import StrEnum

from pydantic import Field

from tests.models.base import ApiModel
from tests.models.response_models import ErrorResponse


class PaymentStatus(StrEnum):
    SUCCESS = "SUCCESS"
    INVALID_CARD = "INVALID_CARD"
    ERROR = "ERROR"


class PaymentResult(ApiModel):
    status: PaymentStatus


class PaymentError(ErrorResponse):
    """Rejected payment: the service nests the payment status into the error body."""

    payment_status: PaymentStatus | None = None


class PaymentResponse(ApiModel):
    id: int
    user_id: str = Field(alias="userId")
    movie_id: int = Field(alias="movieId")
    total: int
    amount: int
    created_at: datetime = Field(alias="createdAt")
    status: PaymentStatus


class PaymentsPage(ApiModel):
    payments: list[PaymentResponse]
    count: int
    page: int
    page_size: int = Field(alias="pageSize")
    page_count: int = Field(alias="pageCount")
