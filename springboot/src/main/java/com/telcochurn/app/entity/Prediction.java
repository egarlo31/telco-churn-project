package com.telcochurn.app.entity;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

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

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

}
