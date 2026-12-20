package com.telcochurn.app.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

/**
 * A prediction request for an existing customer.
 *
 * @param decisionThreshold optional override of the ML service threshold
 */
public record PredictionRequestDto(
        @NotBlank @Size(max = 50)
        String customerId,

        @DecimalMin("0.0") @DecimalMax("1.0")
        BigDecimal decisionThreshold
) {
}
