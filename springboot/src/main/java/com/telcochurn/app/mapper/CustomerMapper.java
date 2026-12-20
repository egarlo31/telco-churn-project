package com.telcochurn.app.mapper;

import com.telcochurn.app.dto.CustomerRequest;
import com.telcochurn.app.dto.CustomerResponse;
import com.telcochurn.app.entity.Customer;

public final class CustomerMapper {

    private CustomerMapper() {
    }

    public static Customer toEntity(CustomerRequest request) {
        Customer customer = new Customer();
        copy(request, customer);
        return customer;
    }

    public static void copy(CustomerRequest request, Customer customer) {
        customer.setCustomerId(request.customerId());
        customer.setGender(request.gender());
        customer.setSeniorCitizen(request.seniorCitizen());
        customer.setPartner(request.partner());
        customer.setDependents(request.dependents());
        customer.setPhoneService(request.phoneService());
        customer.setMultipleLines(request.multipleLines());
        customer.setInternetService(request.internetService());
        customer.setOnlineSecurity(request.onlineSecurity());
        customer.setOnlineBackup(request.onlineBackup());
        customer.setDeviceProtection(request.deviceProtection());
        customer.setTechSupport(request.techSupport());
        customer.setStreamingTv(request.streamingTv());
        customer.setStreamingMovies(request.streamingMovies());
        customer.setContract(request.contract());
        customer.setPaperlessBilling(request.paperlessBilling());
        customer.setPaymentMethod(request.paymentMethod());
        customer.setTenure(request.tenure());
        customer.setMonthlyCharges(request.monthlyCharges());
        customer.setTotalCharges(request.totalCharges());
        customer.setChurn(request.churn());
    }

    public static CustomerResponse toResponse(Customer customer) {
        return new CustomerResponse(
                customer.getCustomerId(),
                customer.getGender(),
                customer.getSeniorCitizen(),
                customer.getPartner(),
                customer.getDependents(),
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
                customer.getTenure(),
                customer.getMonthlyCharges(),
                customer.getTotalCharges(),
                customer.getChurn()
        );
    }
}
