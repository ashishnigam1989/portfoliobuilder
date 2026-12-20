"""RFC 9457 problem+json responses. Bodies never include stacks or SQL."""

from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict


class FieldError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    loc: str
    code: str
    message: str


class Problem(Exception):
    def __init__(
        self,
        status: int,
        error_code: str,
        title: str,
        detail: str,
        *,
        errors: list[FieldError] | None = None,
        meta: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.error_code = error_code
        self.title = title
        self.detail = detail
        self.errors = errors or []
        self.meta = meta or {}
        self.headers = headers or {}


def problem_payload(request: Request, problem: Problem) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": problem.title,
        "status": problem.status,
        "detail": problem.detail,
        "instance": request.url.path,
        "error_code": problem.error_code,
        "request_id": request_id,
        "trace_id": None,
        "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "errors": [item.model_dump() for item in problem.errors],
        "meta": problem.meta,
    }
    return body


def _json(request: Request, problem: Problem) -> JSONResponse:
    return JSONResponse(
        status_code=problem.status,
        content=problem_payload(request, problem),
        media_type="application/problem+json",
        headers=problem.headers,
    )


def install_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def handle_problem(request: Request, exc: Problem) -> JSONResponse:
        return _json(request, exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors: list[FieldError] = []
        for item in exc.errors():
            loc = ".".join(str(part) for part in item.get("loc", []) if part != "body")
            errors.append(
                FieldError(loc=loc or "body", code="validation", message=str(item.get("msg", "")))
            )
        return _json(
            request,
            Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "The request body is not valid.",
                errors=errors,
            ),
        )
