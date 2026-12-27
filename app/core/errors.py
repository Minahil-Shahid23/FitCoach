"""One error shape for the whole API, so the frontend needs only one error handler.

Every failure looks like {"error": {"code", "message", "details"?}}. Stack traces and SQL are
logged on the server and never sent to the client.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

DEFAULT_CODES = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
}


class ApiError(Exception):
    """Raised by services for expected failures.

    It lives in core (not in the web layer) so services can use it without importing FastAPI.
    """

    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def not_found(what: str = "Resource") -> ApiError:
    """Also used for other users' data, so that their ids are not revealed to exist."""
    return ApiError(404, "not_found", f"{what} not found")


def error_response(
    status: int, code: str, message: str, details: Any = None, headers: dict | None = None
) -> JSONResponse:
    """Build the standard error body."""
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status, headers=headers)


async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    return error_response(exc.status, exc.code, exc.message, exc.details, headers)


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # "input" and "ctx" are dropped: they can echo passwords back to the client.
    details = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]
    return error_response(422, "validation_error", "Invalid request", jsonable_encoder(details))


async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = DEFAULT_CODES.get(exc.status_code, "error")
    return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)


async def _rate_limited(_: Request, exc: RateLimitExceeded) -> JSONResponse:
    return error_response(429, "rate_limited", f"Too many requests ({exc.detail}). Try later.")


def install_error_handlers(app: FastAPI) -> None:
    """Route every exception type through the standard shape.

    Unexpected exceptions are handled in the request middleware, which also knows the request id.
    """
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RateLimitExceeded, _rate_limited)
