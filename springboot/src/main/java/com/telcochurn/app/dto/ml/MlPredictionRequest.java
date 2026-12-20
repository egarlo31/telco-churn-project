package com.telcochurn.app.dto.ml;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;

/**
 * Payload accepted by the FastAPI inference service. Field names must match
 * the raw training columns exactly; they are not camelCase on the wire.
 */
public record MlPredictionRequest(
        @JsonProperty("gender") String gender,
        @JsonProperty("SeniorCitizen") Short seniorCitizen,
        @JsonProperty("Partner") String partner,
        @JsonProperty("Dependents") String dependents,
        @JsonProperty("tenure") Integer tenure,
        @JsonProperty("PhoneService") String phoneService,
        @JsonProperty("MultipleLines") String multipleLines,
        @JsonProperty("InternetService") String internetService,
        @JsonProperty("OnlineSecurity") String onlineSecurity,
        @JsonProperty("OnlineBackup") String onlineBackup,
        @JsonProperty("DeviceProtection") String deviceProtection,
        @JsonProperty("TechSupport") String techSupport,
        @JsonProperty("StreamingTV") String streamingTv,
        @JsonProperty("StreamingMovies") String streamingMovies,
        @JsonProperty("Contract") String contract,
        @JsonProperty("PaperlessBilling") String paperlessBilling,
        @JsonProperty("PaymentMethod") String paymentMethod,
        @JsonProperty("MonthlyCharges") BigDecimal monthlyCharges,
        @JsonProperty("TotalCharges") BigDecimal totalCharges,
        @JsonProperty("decision_threshold") BigDecimal decisionThreshold
) {
}
