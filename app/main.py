from __future__ import annotations

import json
import logging
import math
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes.health import router as health_router
from app.api.routes.prediction import router as prediction_router
from app.core.config import Settings, get_settings
from app.core.errors import ModelNotReadyError
from app.core.logging import configure_logging
from app.services.model_service import ModelService

logger = logging.getLogger(__name__)


def _json_safe(value):
    """Make validation error context serializable.

    Pydantic echoes the offending input. Non-finite floats (NaN, Infinity)
    are not valid JSON, and Starlette refuses to encode them, which used to
    turn a 422 into a 500.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info(
            "loading_model",
            extra={"model_path": str(settings.model_path)},
        )
        app.state.settings = settings
        app.state.model_service = ModelService(
            model_path=settings.model_path,
            decision_threshold=settings.decision_threshold,
        )
        logger.info(
            "model_loaded",
            extra={"model_version": settings.model_version},
        )
        yield
        app.state.model_service = None
        logger.info("shutdown")

    app = FastAPI(
        title="Telco Churn Inference API",
        version=settings.app_version,
        description="Serves churn probabilities from the fitted LightGBM pipeline.",
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = _json_safe(exc.errors())
        logger.warning(
            "request_validation_failed",
            extra={"path": request.url.path, "errors": errors},
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": errors},
        )

    @app.exception_handler(ModelNotReadyError)
    async def model_not_ready_handler(
        request: Request, exc: ModelNotReadyError
    ) -> JSONResponse:
        logger.error("model_not_ready", extra={"error": str(exc)})
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "The inference model is not available."},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("unhandled_error")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
        )

    app.include_router(health_router)
    app.include_router(prediction_router)
    return app


app = create_app()
