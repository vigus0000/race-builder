"""Error body (docs/contract.md section 9.2)."""

from typing import Literal

from app.schemas.base import ContractModel

ErrorCode = Literal[
    "validation_error",
    "not_found",
    "forbidden",
    "conflict",
    "bad_request",
    "internal_error",
]


class ErrorDetail(ContractModel):
    path: str
    reason: str


class ErrorInfo(ContractModel):
    code: ErrorCode
    message: str
    details: list[ErrorDetail]


class ErrorBody(ContractModel):
    error: ErrorInfo
