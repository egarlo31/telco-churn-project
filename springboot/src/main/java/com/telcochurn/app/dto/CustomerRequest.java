package com.telcochurn.app.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

/**
 * Raw customer attributes. The validation rules mirror the trained pipeline's
 * accepted values and the PostgreSQL CHECK constraints.
 */
public record CustomerRequest(

        @NotBlank @Size(max = 50)
        String customerId,

        @NotBlank @Pattern(regexp = "Male|Female")
        String gender,

        @NotNull @Min(0) @Max(1)
        Short seniorCitizen,

        @NotBlank @Pattern(regexp = "Yes|No")
        String partner,

        @NotBlank @Pattern(regexp = "Yes|No")
        String dependents,

        @NotBlank @Pattern(regexp = "Yes|No")
        String phoneService,

        @NotBlank @Pattern(regexp = "Yes|No|No phone service")
        String multipleLines,

        @NotBlank @Pattern(regexp = "Fiber optic|DSL|No")
        String internetService,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String onlineSecurity,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String onlineBackup,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String deviceProtection,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String techSupport,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String streamingTv,

        @NotBlank @Pattern(regexp = "Yes|No|No internet service")
        String streamingMovies,

        @NotBlank @Pattern(regexp = "Month-to-month|Two year|One year")
        String contract,

        @NotBlank @Pattern(regexp = "Yes|No")
        String paperlessBilling,

        @NotBlank
        @Pattern(regexp = "Electronic check|Mailed check|Bank transfer \\(automatic\\)|Credit card \\(automatic\\)")
        String paymentMethod,

        @NotNull @Min(0)
        Integer tenure,

        @NotNull @DecimalMin("0.0")
        BigDecimal monthlyCharges,

        @NotNull @DecimalMin("0.0")
        BigDecimal totalCharges,

        @Pattern(regexp = "Yes|No")
        String churn
) {
}
