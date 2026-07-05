"""Consistent error envelope and exception handlers.

Envelope shape (09_API_ENDPOINTS.md §15):

    {"error": {"code": "...", "message": "...", "details": {...},
               "request_id": "..."}}

Rules: never include secrets, never include tracebacks, always include a
request_id so server logs can be correlated.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


class APIError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def error_response(
    code: str,
    message: str,
    status_code: int,
    details: dict[str, Any] | list[Any] | None = None,
    request_id: str | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
                "request_id": request_id or request_id_var.get(),
            }
        },
    )


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None) or request_id_var.get()


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def api_error_handler(request: Request, exc: APIError) -> JSONResponse:
        return error_response(
            exc.code, exc.message, exc.status_code, exc.details,
            request_id=_request_id(request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Sanitize: keep loc/msg/type, DROP "input" and "ctx" so a secret
        # submitted in a malformed body is never echoed back.
        details = [
            {
                "loc": [str(part) for part in err.get("loc", [])],
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return error_response(
            "validation_error",
            "Request validation failed.",
            422,
            details,
            request_id=_request_id(request),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        # Full traceback goes to server logs (through the redaction filter);
        # the client gets a generic message plus the request_id.
        logger.exception("Unhandled exception while processing request")
        return error_response(
            "internal_error",
            "An internal error occurred. Check server logs using the request_id.",
            500,
            request_id=_request_id(request),
        )
