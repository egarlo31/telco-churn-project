package com.telcochurn.app.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.telcochurn.app.dto.CustomerRequest;
import com.telcochurn.app.dto.CustomerResponse;
import com.telcochurn.app.exception.DuplicateResourceException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.service.CustomerService;
import com.telcochurn.app.support.TestCustomers;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.data.util.TypeInformation;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@AutoConfigureMockMvc(addFilters = false) // authentication is covered by SecurityIntegrationTest
@WebMvcTest(CustomerController.class)
class CustomerControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @MockitoBean
    private CustomerService customerService;

    private CustomerResponse response() {
        CustomerRequest request = TestCustomers.validRequest();
        return new CustomerResponse(
                request.customerId(), request.gender(), request.seniorCitizen(),
                request.partner(), request.dependents(), request.phoneService(),
                request.multipleLines(), request.internetService(), request.onlineSecurity(),
                request.onlineBackup(), request.deviceProtection(), request.techSupport(),
                request.streamingTv(), request.streamingMovies(), request.contract(),
                request.paperlessBilling(), request.paymentMethod(), request.tenure(),
                request.monthlyCharges(), request.totalCharges(), request.churn()
        );
    }

    @Test
    void createReturns201() throws Exception {
        when(customerService.create(any())).thenReturn(response());

        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.customerId").value(TestCustomers.CUSTOMER_ID));
    }

    @ParameterizedTest
    @CsvSource({"70.705, 400", "70.7, 201", "70.70, 201", "99999999.99, 201"})
    void chargesAcceptAtMostTwoDecimals(String amount, int expected) throws Exception {
        when(customerService.create(any())).thenReturn(response());
        ObjectNode body = objectMapper.valueToTree(TestCustomers.validRequest());
        body.put("monthlyCharges", new java.math.BigDecimal(amount));

        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body.toString()))
                .andExpect(status().is(expected));
    }

    @Test
    void createRejectsInvalidPayload() throws Exception {
        CustomerRequest invalid = new CustomerRequest(
                "", "Robot", (short) 0, "Yes", "No", "Yes", "No", "Fiber optic",
                "No", "Yes", "No", "No", "Yes", "No", "Month-to-month", "Yes",
                "Electronic check", -1, new java.math.BigDecimal("-1"),
                new java.math.BigDecimal("10"), "Maybe"
        );

        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(invalid)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors.customerId").exists())
                .andExpect(jsonPath("$.fieldErrors.gender").exists())
                .andExpect(jsonPath("$.fieldErrors.tenure").exists());
    }

    @Test
    void createReturns409ForDuplicates() throws Exception {
        when(customerService.create(any()))
                .thenThrow(new DuplicateResourceException("Customer already exists"));

        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isConflict());
    }

    @Test
    void getReturnsCustomer() throws Exception {
        when(customerService.get(TestCustomers.CUSTOMER_ID)).thenReturn(response());

        mockMvc.perform(get("/api/customers/{id}", TestCustomers.CUSTOMER_ID))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.internetService").value("Fiber optic"));
    }

    @Test
    void getReturns404WhenMissing() throws Exception {
        when(customerService.get("MISSING"))
                .thenThrow(new ResourceNotFoundException("Customer not found: MISSING"));

        mockMvc.perform(get("/api/customers/{id}", "MISSING"))
                .andExpect(status().isNotFound());
    }

    @Test
    void updateReturnsUpdatedCustomer() throws Exception {
        when(customerService.update(eq(TestCustomers.CUSTOMER_ID), any())).thenReturn(response());

        mockMvc.perform(put("/api/customers/{id}", TestCustomers.CUSTOMER_ID)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isOk());
    }

    @Test
    void deleteReturns204() throws Exception {
        mockMvc.perform(delete("/api/customers/{id}", TestCustomers.CUSTOMER_ID))
                .andExpect(status().isNoContent());
    }

    @Test
    void deleteReturns404WhenMissing() throws Exception {
        doThrow(new ResourceNotFoundException("Customer not found"))
                .when(customerService).delete("MISSING");

        mockMvc.perform(delete("/api/customers/{id}", "MISSING"))
                .andExpect(status().isNotFound());
    }

    @Test
    void unknownSortPropertyReturns400() throws Exception {
        when(customerService.list(any())).thenThrow(new PropertyReferenceException(
                "campoInexistente", TypeInformation.of(CustomerResponse.class), List.of()));

        mockMvc.perform(get("/api/customers").param("sort", "campoInexistente"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message")
                        .value("Unknown property 'campoInexistente' in sort or filter."));
    }

    private ResultActions postWith(String... overrides)
            throws Exception {
        ObjectNode body = objectMapper.valueToTree(TestCustomers.validRequest());
        for (int i = 0; i < overrides.length; i += 2) {
            body.put(overrides[i], overrides[i + 1]);
        }
        return mockMvc.perform(post("/api/customers")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(body)));
    }

    @ParameterizedTest
    @CsvSource({
            "tenure, 101",
            "monthlyCharges, 100000000",
            "totalCharges, 1000000000000",
            "customerId, a/b",
            "customerId, a\\b",
            "customerId, a;b",
            "customerId, a%b",
            "customerId, ..",
            "multipleLines, No phone service",
            "onlineSecurity, No internet service",
            "streamingMovies, No internet service"
    })
    void createRejectsValuesThatCannotBeUsedLater(String field, String value) throws Exception {
        postWith(field, value)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors." + field).exists());
    }

    @ParameterizedTest
    @CsvSource({
            "tenure, 100",
            "totalCharges, 99999999.99",
            "customerId, 7590-VHVEG",
            "customerId, José Pérez.1"
    })
    void createAcceptsBoundaryValues(String field, String value) throws Exception {
        when(customerService.create(any())).thenReturn(response());
        postWith(field, value).andExpect(status().isCreated());
    }

    @Test
    void createReportsEveryAddOnWhenServicesAreAbsent() throws Exception {
        postWith("phoneService", "No", "internetService", "No")
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors.length()").value(7))
                .andExpect(jsonPath("$.fieldErrors.multipleLines")
                        .value("must be 'No phone service' when phoneService is 'No'"));
    }

    @Test
    void createAcceptsCustomerWithoutServices() throws Exception {
        when(customerService.create(any())).thenReturn(response());
        String none = "No internet service";
        postWith("phoneService", "No", "multipleLines", "No phone service",
                "internetService", "No", "onlineSecurity", none, "onlineBackup", none,
                "deviceProtection", none, "techSupport", none, "streamingTv", none,
                "streamingMovies", none)
                .andExpect(status().isCreated());
    }

    @Test
    void errorsAreJsonEvenWhenClientDoesNotAcceptJson() throws Exception {
        when(customerService.get("MISSING"))
                .thenThrow(new ResourceNotFoundException("Customer not found: MISSING"));

        mockMvc.perform(get("/api/customers/{id}", "MISSING").accept(MediaType.APPLICATION_XML))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.status").value(404));
    }

    @Test
    void unsupportedAcceptHeaderReturns406() throws Exception {
        when(customerService.get(TestCustomers.CUSTOMER_ID)).thenReturn(response());

        mockMvc.perform(get("/api/customers/{id}", TestCustomers.CUSTOMER_ID)
                        .accept(MediaType.APPLICATION_XML))
                .andExpect(status().isNotAcceptable())
                .andExpect(jsonPath("$.status").value(406));
    }
}
