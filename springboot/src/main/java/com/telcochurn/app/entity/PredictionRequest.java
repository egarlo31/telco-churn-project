package com.telcochurn.app.entity;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "prediction_requests")
public class PredictionRequest {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "request_id", nullable = false)
    private Long requestId;

    @Column(name = "customer_id", nullable = false, length = 50)
    private String customerId;

    @Column(name = "gender", nullable = false, length = 10)
    private String gender;

    @Column(name = "senior_citizen", nullable = false)
    private Short seniorCitizen;

    @Column(name = "partner", nullable = false, length = 3)
    private String partner;

    @Column(name = "dependents", nullable = false, length = 3)
    private String dependents;

    @Column(name = "phone_service", nullable = false, length = 3)
    private String phoneService;

    @Column(name = "multiple_lines", nullable = false, length = 50)
    private String multipleLines;

    @Column(name = "internet_service", nullable = false, length = 50)
    private String internetService;

    @Column(name = "online_security", nullable = false, length = 50)
    private String onlineSecurity;

    @Column(name = "online_backup", nullable = false, length = 50)
    private String onlineBackup;

    @Column(name = "device_protection", nullable = false, length = 50)
    private String deviceProtection;

    @Column(name = "tech_support", nullable = false, length = 50)
    private String techSupport;

    @Column(name = "streaming_tv", nullable = false, length = 50)
    private String streamingTv;

    @Column(name = "streaming_movies", nullable = false, length = 50)
    private String streamingMovies;

    @Column(name = "contract", nullable = false, length = 50)
    private String contract;

    @Column(name = "paperless_billing", nullable = false, length = 50)
    private String paperlessBilling;

    @Column(name = "payment_method", nullable = false, length = 50)
    private String paymentMethod;

    @Column(name = "tenure", nullable = false)
    private Integer tenure;

    @Column(name = "monthly_charges", nullable = false, precision = 10, scale = 2)
    private BigDecimal monthlyCharges;

    @Column(name = "total_charges", nullable = false, precision = 10, scale = 2)
    private BigDecimal totalCharges;

}
