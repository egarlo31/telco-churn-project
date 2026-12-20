package com.telcochurn.app.dto;

import java.math.BigDecimal;
import java.time.Instant;

public record PredictionResponseDto(
        Long requestId,
        Long predictionId,
        String customerId,
        BigDecimal churnProbability,
        boolean churnPrediction,
        BigDecimal decisionThreshold,
        String modelVersion,
        Instant createdAt
) {
}
