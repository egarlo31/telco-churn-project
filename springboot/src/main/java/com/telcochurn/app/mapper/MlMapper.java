package com.telcochurn.app.mapper;

import com.telcochurn.app.dto.ml.MlPredictionRequest;
import com.telcochurn.app.entity.Customer;
import java.math.BigDecimal;

public final class MlMapper {

    private MlMapper() {
    }

    public static MlPredictionRequest toMlRequest(Customer customer, BigDecimal decisionThreshold) {
        return new MlPredictionRequest(
                customer.getGender(),
                customer.getSeniorCitizen(),
                customer.getPartner(),
                customer.getDependents(),
                customer.getTenure(),
                customer.getPhoneService(),
                customer.getMultipleLines(),
                customer.getInternetService(),
                customer.getOnlineSecurity(),
                customer.getOnlineBackup(),
                customer.getDeviceProtection(),
                customer.getTechSupport(),
                customer.getStreamingTv(),
                customer.getStreamingMovies(),
                customer.getContract(),
                customer.getPaperlessBilling(),
                customer.getPaymentMethod(),
                customer.getMonthlyCharges(),
                customer.getTotalCharges(),
                decisionThreshold
        );
    }
}
