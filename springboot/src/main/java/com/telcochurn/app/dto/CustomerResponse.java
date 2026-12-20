package com.telcochurn.app.dto;

import java.math.BigDecimal;

public record CustomerResponse(
        String customerId,
        String gender,
        Short seniorCitizen,
        String partner,
        String dependents,
        String phoneService,
        String multipleLines,
        String internetService,
        String onlineSecurity,
        String onlineBackup,
        String deviceProtection,
        String techSupport,
        String streamingTv,
        String streamingMovies,
        String contract,
        String paperlessBilling,
        String paymentMethod,
        Integer tenure,
        BigDecimal monthlyCharges,
        BigDecimal totalCharges,
        String churn
) {
}
