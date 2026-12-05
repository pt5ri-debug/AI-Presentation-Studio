"""FastAPI application factory.

``create_app`` is the only supported entry point so tests and the desktop shell
can supply isolated settings and data directories.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.ai.secrets import MemorySecretStore, SecretStore, default_secret_store
from app.api.v1.router import api_router
from app.api.v1.routes import health
from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorBody, ErrorResponse
from app.core.logging import configure_logging
from app.core.paths import ensure_private_dir
from app.core.security import TOKEN_HEADER, ensure_app_token
from app.db.engine import Database
from app.domain.repositories.ai import AIRepository
from app.domain.repositories.projects import ProjectRepository
from app.services.ai import AIService
from app.services.content import build_content_service, build_plan_service
from app.services.presentations import build_presentation_service
from app.services.quality import build_quality_service

REQUEST_ID_HEADER = "x-request-id"

_HTTP_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    429: "too_many_requests",
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict[str, object] | None = None,
    request: Request | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details or {},
            request_id=_request_id(request) if request is not None else None,
        )
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def _secret_store(settings: Settings, override: SecretStore | None) -> SecretStore:
    if override is not None:
        return override
    if settings.ai_secret_backend == "memory":  # noqa: S105 - backend name, not a password
        return MemorySecretStore()
    return default_secret_store()


def create_app(
    settings: Settings | None = None, *, secret_store: SecretStore | None = None
) -> FastAPI:
    settings = settings or get_settings()
    logger = configure_logging(settings)
    ensure_private_dir(settings.resolved_data_dir)
    token = ensure_app_token(settings.token_path)

    database = Database(settings.database_path)
    database.initialize()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.content.generation.start_poller()
        try:
            yield
        finally:
            await application.state.content.generation.stop_poller()
            await application.state.ai.shutdown()

    app = FastAPI(
        title="AI Presentation Studio API",
        version=__version__,
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.db = database
    app.state.app_token = token

    ai = AIService(
        AIRepository(database),
        _secret_store(settings, secret_store),
        retry_base_delay=settings.ai_retry_base_delay,
    )
    ai.jobs.max_concurrency = settings.ai_max_concurrency
    ai.startup()
    app.state.ai = ai

    content = build_content_service(database, build_plan_service(database), ai)
    content.generation.startup()
    app.state.content = content

    app.state.presentations = build_presentation_service(
        database,
        content,
        build_plan_service(database),
        ProjectRepository(database),
        settings.resolved_data_dir,
    )
    app.state.quality = build_quality_service(
        database,
        app.state.presentations,
        content,
        build_plan_service(database),
        ProjectRepository(database),
        settings.resolved_data_dir,
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[object]]
    ) -> object:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers[REQUEST_ID_HEADER] = request_id
        for header, value in SECURITY_HEADERS.items():
            response.headers[header] = value
        logger.info(
            "request completed",
            extra={
                "event": "http_request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    async def handle_app_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, AppError)
        if exc.status_code >= 500:
            logger.error(
                "application error",
                extra={"event": "app_error", "request_id": _request_id(request)},
                exc_info=exc,
            )
        return _error_response(
            exc.status_code,
            exc.code,
            exc.message,
            details=exc.details,
            request=request,
        )

    async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        errors = [
            {
                "loc": list(error.get("loc", ())),
                "msg": str(error.get("msg", "")),
                "type": str(error.get("type", "")),
            }
            for error in exc.errors()
        ]
        return _error_response(
            422,
            "validation_failed",
            "The request payload is invalid.",
            details={"errors": errors},
            request=request,
        )

    async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, StarletteHTTPException)
        code = _HTTP_ERROR_CODES.get(exc.status_code, "http_error")
        return _error_response(exc.status_code, code, str(exc.detail), request=request)

    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled error",
            extra={"event": "unhandled_error", "request_id": _request_id(request)},
        )
        return _error_response(
            500,
            "internal_error",
            "An unexpected error occurred. See the local log for details.",
            request=request,
        )

    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["content-type", TOKEN_HEADER, REQUEST_ID_HEADER],
        )

    app.include_router(health.router, prefix="/health")
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"name": "AI Presentation Studio API", "version": __version__}

    logger.info("backend started", extra={"event": "app_started"})
    return app
