"""Every error response has the shape of docs/contract.md section 9.2."""

import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.errors import ErrorBody, ErrorCode, ErrorDetail, ErrorInfo

_STATUS: dict[ErrorCode, int] = {
    "validation_error": 422,
    "not_found": 404,
    "forbidden": 403,
    "conflict": 409,
    "bad_request": 400,
    "internal_error": 500,
}
_MESSAGES: dict[ErrorCode, str] = {
    "validation_error": "請求內容不符合契約",
    "not_found": "找不到資源",
    "forbidden": "無權存取此資源",
    "conflict": "與現有資料衝突",
    "bad_request": "請求不正確",
    "internal_error": "伺服器發生未預期的錯誤",
}

# Declared on the application so that OpenAPI describes the real error bodies.
ERROR_RESPONSES = {status: {"model": ErrorBody} for status in _STATUS.values()}


class ApiError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str | None = None,
        details: list[ErrorDetail] | None = None,
    ) -> None:
        super().__init__(message or _MESSAGES[code])
        self.code = code
        self.message = message or _MESSAGES[code]
        self.details = details


def unbuildable(message: str, problems: list[tuple[str, str]]) -> ApiError:
    """A car that the catalog or the budget refuses (contract section 9.3)."""
    details = [ErrorDetail(path=path, reason=reason) for path, reason in problems]
    return ApiError("validation_error", message, details)


def _response(
    code: ErrorCode,
    message: str | None = None,
    details: list[ErrorDetail] | None = None,
    status: int | None = None,
) -> JSONResponse:
    body = ErrorBody(
        error=ErrorInfo(
            code=code, message=message or _MESSAGES[code], details=details or []
        )
    )
    return JSONResponse(body.model_dump(mode="json"), status or _STATUS[code])


def _detail(error: dict) -> ErrorDetail:
    """Convert one Pydantic error. Paths are dotted, list indexes in brackets."""
    if error["type"] == "json_invalid":
        return ErrorDetail(path="", reason="JSON 格式錯誤")
    location = list(error["loc"][1:])  # drop "body", "path", ...
    index = error.get("ctx", {}).get("index")
    if index is not None:
        location.append(index)
    path = ""
    for part in location:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else str(part)
    return ErrorDetail(path=path, reason=error["msg"])


async def _on_api_error(_: Request, error: ApiError) -> JSONResponse:
    return _response(error.code, error.message, error.details)


async def _on_validation_error(
    _: Request, error: RequestValidationError
) -> JSONResponse:
    return _response("validation_error", details=[_detail(e) for e in error.errors()])


async def _on_http_error(_: Request, error: HTTPException) -> JSONResponse:
    """Errors raised by the framework itself, such as an unknown route."""
    by_status = {status: code for code, status in _STATUS.items()}
    fallback = "internal_error" if error.status_code >= 500 else "bad_request"
    code = by_status.get(error.status_code, fallback)
    return _response(code, status=error.status_code)


async def _on_integrity_error(_: Request, __: sqlite3.IntegrityError) -> JSONResponse:
    return _response("conflict")


async def _on_unexpected_error(_: Request, __: Exception) -> JSONResponse:
    # The exception is re-raised and logged by the server; nothing leaks here.
    return _response("internal_error")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _on_api_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(sqlite3.IntegrityError, _on_integrity_error)
    app.add_exception_handler(Exception, _on_unexpected_error)
