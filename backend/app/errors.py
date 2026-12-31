"""Errors reach the client as {"error": key, "fields": {name: key}}; the UI translates the keys."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("scrapintel")

FIELD_KEYS = {
    "missing": "required",
    "string_too_short": "tooShort",
    "string_too_long": "tooLong",
}
OWN_KEYS = {"required", "invalidEmail", "invalidPhone", "weakPassword", "reasonRequired"}
HTTP_KEYS = {401: "signInRequired", 403: "forbidden", 404: "notFound", 405: "notFound"}


class AppError(Exception):
    def __init__(self, status: int, key: str, fields: dict[str, str] | None = None):
        super().__init__(key)
        self.status, self.key, self.fields = status, key, fields


def error_response(status: int, key: str, fields: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"error": key, **({"fields": fields} if fields else {})}, status)


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(_request: Request, exc: AppError):
        return error_response(exc.status, exc.key, exc.fields)

    @app.exception_handler(RequestValidationError)
    def validation_error(_request: Request, exc: RequestValidationError):
        # Never echo the input back: it can contain a password.
        fields = {}
        for item in exc.errors():
            kind = item["type"]
            fields[str(item["loc"][-1])] = kind if kind in OWN_KEYS else FIELD_KEYS.get(kind, "invalidValue")
        return error_response(422, "checkFields", fields)

    @app.exception_handler(HTTPException)
    def http_error(_request: Request, exc: HTTPException):
        return error_response(exc.status_code, HTTP_KEYS.get(exc.status_code, "badRequest"))

    @app.exception_handler(Exception)
    def unexpected(request: Request, exc: Exception):
        log.error("Unhandled error on %s %r", request.method, request.url.path, exc_info=exc)
        return error_response(500, "serverError")
