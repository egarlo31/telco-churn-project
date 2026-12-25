package com.telcochurn.app.dto.ml;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;

public record MlPredictionResponse(
        @JsonProperty("request_id") String requestId,
        @JsonProperty("churn_probability") BigDecimal churnProbability,
        @JsonProperty("churn_prediction") Boolean churnPrediction,
        @JsonProperty("decision_threshold") BigDecimal decisionThreshold,
        @JsonProperty("model_version") String modelVersion
) {
}
