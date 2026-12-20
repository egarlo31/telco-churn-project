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

/**
 * Immutable snapshot of the customer attributes sent to the ML service.
 *
 * <p>Instances are created with {@link #fromCustomer(Customer)} so the entity
 * stays read-only for the rest of the application.</p>
 */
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

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    public PredictionRequest() {
    }

    public static PredictionRequest fromCustomer(Customer customer) {
        PredictionRequest request = new PredictionRequest();
        request.customerId = customer.getCustomerId();
        request.gender = customer.getGender();
        request.seniorCitizen = customer.getSeniorCitizen();
        request.partner = customer.getPartner();
        request.dependents = customer.getDependents();
        request.phoneService = customer.getPhoneService();
        request.multipleLines = customer.getMultipleLines();
        request.internetService = customer.getInternetService();
        request.onlineSecurity = customer.getOnlineSecurity();
        request.onlineBackup = customer.getOnlineBackup();
        request.deviceProtection = customer.getDeviceProtection();
        request.techSupport = customer.getTechSupport();
        request.streamingTv = customer.getStreamingTv();
        request.streamingMovies = customer.getStreamingMovies();
        request.contract = customer.getContract();
        request.paperlessBilling = customer.getPaperlessBilling();
        request.paymentMethod = customer.getPaymentMethod();
        request.tenure = customer.getTenure();
        request.monthlyCharges = customer.getMonthlyCharges();
        request.totalCharges = customer.getTotalCharges();
        return request;
    }

    public Long getRequestId() {
        return requestId;
    }

    public String getCustomerId() {
        return customerId;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
