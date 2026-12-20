package com.telcochurn.app.support;

import com.telcochurn.app.dto.CustomerRequest;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.mapper.CustomerMapper;
import java.math.BigDecimal;

public final class TestCustomers {

    public static final String CUSTOMER_ID = "TEST-001";

    private TestCustomers() {
    }

    public static CustomerRequest validRequest() {
        return new CustomerRequest(
                CUSTOMER_ID,
                "Male",
                (short) 0,
                "Yes",
                "No",
                "Yes",
                "No",
                "Fiber optic",
                "No",
                "Yes",
                "No",
                "No",
                "Yes",
                "No",
                "Month-to-month",
                "Yes",
                "Electronic check",
                12,
                new BigDecimal("79.50"),
                new BigDecimal("954.00"),
                "No"
        );
    }

    public static Customer validCustomer() {
        return CustomerMapper.toEntity(validRequest());
    }
}
