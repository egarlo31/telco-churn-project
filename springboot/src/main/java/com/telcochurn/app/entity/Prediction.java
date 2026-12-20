package com.telcochurn.app.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;
import org.hibernate.annotations.CreationTimestamp;

@Entity
@Table(name = "predictions")
public class Prediction {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "prediction_id", nullable = false)
    private Long predictionId;

    @Column(name = "request_id", nullable = false)
    private Long requestId;

    @Column(name = "churn_prediction", nullable = false, length = 3)
    private String churnPrediction;

    @Column(name = "churn_probability", nullable = false, precision = 5, scale = 4)
    private BigDecimal churnProbability;

    @Column(name = "decision_threshold", nullable = false, precision = 5, scale = 4)
    private BigDecimal decisionThreshold;

    @Column(name = "model_version", nullable = false, length = 50)
    private String modelVersion;

    @Column(name = "ml_request_id", length = 64)
    private String mlRequestId;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    public Prediction() {
    }

    public Long getPredictionId() {
        return predictionId;
    }

    public Long getRequestId() {
        return requestId;
    }

    public void setRequestId(Long requestId) {
        this.requestId = requestId;
    }

    public String getChurnPrediction() {
        return churnPrediction;
    }

    public void setChurnPrediction(String churnPrediction) {
        this.churnPrediction = churnPrediction;
    }

    public BigDecimal getChurnProbability() {
        return churnProbability;
    }

    public void setChurnProbability(BigDecimal churnProbability) {
        this.churnProbability = churnProbability;
    }

    public BigDecimal getDecisionThreshold() {
        return decisionThreshold;
    }

    public void setDecisionThreshold(BigDecimal decisionThreshold) {
        this.decisionThreshold = decisionThreshold;
    }

    public String getModelVersion() {
        return modelVersion;
    }

    public void setModelVersion(String modelVersion) {
        this.modelVersion = modelVersion;
    }

    public String getMlRequestId() {
        return mlRequestId;
    }

    public void setMlRequestId(String mlRequestId) {
        this.mlRequestId = mlRequestId;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
