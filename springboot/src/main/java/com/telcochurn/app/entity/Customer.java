package com.telcochurn.app.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.math.BigDecimal;
import org.springframework.data.domain.Persistable;

@Entity
@Table(name = "customers")
public class Customer implements Persistable<String> {

    @Id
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

    @Column(name = "churn", length = 3)
    private String churn;

    /**
     * The ID is assigned by the client, so Spring Data cannot tell a new row
     * from an existing one. Without this flag {@code save} runs a merge: one
     * extra SELECT per insert, and a customer created concurrently would be
     * silently overwritten instead of failing on the primary key.
     */
    @Transient
    private boolean stored;

    public Customer() {
    }

    @Override
    public String getId() {
        return customerId;
    }

    @Override
    public boolean isNew() {
        return !stored;
    }

    @PostLoad
    @PostPersist
    void markStored() {
        this.stored = true;
    }

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getGender() {
        return gender;
    }

    public void setGender(String gender) {
        this.gender = gender;
    }

    public Short getSeniorCitizen() {
        return seniorCitizen;
    }

    public void setSeniorCitizen(Short seniorCitizen) {
        this.seniorCitizen = seniorCitizen;
    }

    public String getPartner() {
        return partner;
    }

    public void setPartner(String partner) {
        this.partner = partner;
    }

    public String getDependents() {
        return dependents;
    }

    public void setDependents(String dependents) {
        this.dependents = dependents;
    }

    public String getPhoneService() {
        return phoneService;
    }

    public void setPhoneService(String phoneService) {
        this.phoneService = phoneService;
    }

    public String getMultipleLines() {
        return multipleLines;
    }

    public void setMultipleLines(String multipleLines) {
        this.multipleLines = multipleLines;
    }

    public String getInternetService() {
        return internetService;
    }

    public void setInternetService(String internetService) {
        this.internetService = internetService;
    }

    public String getOnlineSecurity() {
        return onlineSecurity;
    }

    public void setOnlineSecurity(String onlineSecurity) {
        this.onlineSecurity = onlineSecurity;
    }

    public String getOnlineBackup() {
        return onlineBackup;
    }

    public void setOnlineBackup(String onlineBackup) {
        this.onlineBackup = onlineBackup;
    }

    public String getDeviceProtection() {
        return deviceProtection;
    }

    public void setDeviceProtection(String deviceProtection) {
        this.deviceProtection = deviceProtection;
    }

    public String getTechSupport() {
        return techSupport;
    }

    public void setTechSupport(String techSupport) {
        this.techSupport = techSupport;
    }

    public String getStreamingTv() {
        return streamingTv;
    }

    public void setStreamingTv(String streamingTv) {
        this.streamingTv = streamingTv;
    }

    public String getStreamingMovies() {
        return streamingMovies;
    }

    public void setStreamingMovies(String streamingMovies) {
        this.streamingMovies = streamingMovies;
    }

    public String getContract() {
        return contract;
    }

    public void setContract(String contract) {
        this.contract = contract;
    }

    public String getPaperlessBilling() {
        return paperlessBilling;
    }

    public void setPaperlessBilling(String paperlessBilling) {
        this.paperlessBilling = paperlessBilling;
    }

    public String getPaymentMethod() {
        return paymentMethod;
    }

    public void setPaymentMethod(String paymentMethod) {
        this.paymentMethod = paymentMethod;
    }

    public Integer getTenure() {
        return tenure;
    }

    public void setTenure(Integer tenure) {
        this.tenure = tenure;
    }

    public BigDecimal getMonthlyCharges() {
        return monthlyCharges;
    }

    public void setMonthlyCharges(BigDecimal monthlyCharges) {
        this.monthlyCharges = monthlyCharges;
    }

    public BigDecimal getTotalCharges() {
        return totalCharges;
    }

    public void setTotalCharges(BigDecimal totalCharges) {
        this.totalCharges = totalCharges;
    }

    public String getChurn() {
        return churn;
    }

    public void setChurn(String churn) {
        this.churn = churn;
    }
}
