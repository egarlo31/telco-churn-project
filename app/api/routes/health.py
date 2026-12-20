from fastapi import APIRouter, Request, Response, status

from app.schemas.prediction import HealthResponse, ReadinessResponse

router = APIRouter(tags=["operations"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Liveness probe: the process is running."""
    model_service = getattr(request.app.state, "model_service", None)
    return HealthResponse(
        status="ok",
        version=request.app.state.settings.app_version,
        model_loaded=model_service is not None,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"description": "Model not loaded"}},
)
def ready(request: Request, response: Response) -> ReadinessResponse:
    """Readiness probe: the model is loaded and can serve traffic."""
    model_service = getattr(request.app.state, "model_service", None)

    if model_service is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="not_ready",
            model_loaded=False,
            model_version=request.app.state.settings.model_version,
        )

    return ReadinessResponse(
        status="ready",
        model_loaded=True,
        model_version=request.app.state.settings.model_version,
    )
