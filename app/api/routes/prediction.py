from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, HTTPException, Request, status

from app.schemas.prediction import PredictionRequest, PredictionResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["prediction"])


@router.post(
    "/predict",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Predict customer churn probability",
)
def predict(payload: PredictionRequest, request: Request) -> PredictionResponse:
    request_id = str(uuid.uuid4())
    service = request.app.state.model_service

    features = payload.model_dump(exclude={"decision_threshold"})

    try:
        result = service.predict(
            features,
            decision_threshold=payload.decision_threshold,
        )
    except ValueError as exc:
        logger.warning(
            "invalid_prediction_request",
            extra={"request_id": request_id, "error": str(exc)},
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    logger.info(
        "prediction_served",
        extra={
            "request_id": request_id,
            "churn_probability": result.churn_probability,
            "churn_prediction": result.churn_prediction,
            "decision_threshold": result.decision_threshold,
        },
    )

    return PredictionResponse(
        request_id=request_id,
        churn_probability=result.churn_probability,
        churn_prediction=result.churn_prediction,
        decision_threshold=result.decision_threshold,
        model_version=request.app.state.settings.model_version,
    )
