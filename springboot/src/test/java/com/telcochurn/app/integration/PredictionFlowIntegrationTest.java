package com.telcochurn.app.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.repository.CustomerRepository;
import com.telcochurn.app.repository.PredictionRepository;
import com.telcochurn.app.repository.PredictionRequestRepository;
import com.telcochurn.app.support.TestCustomers;
import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@WithMockUser(roles = "API_USER")
class PredictionFlowIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private CustomerRepository customerRepository;

    @Autowired
    private PredictionRequestRepository predictionRequestRepository;

    @Autowired
    private PredictionRepository predictionRepository;

    @MockitoBean
    private MlClient mlClient;

    @BeforeEach
    void cleanDatabase() {
        predictionRepository.deleteAll();
        predictionRequestRepository.deleteAll();
        customerRepository.deleteAll();
    }

    @Test
    void healthEndpointIsUp() throws Exception {
        mockMvc.perform(get("/api/health")).andExpect(status().isOk());
        mockMvc.perform(get("/actuator/health")).andExpect(status().isOk());
    }

    @Test
    void customerCrudRoundTrip() throws Exception {
        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isCreated());

        mockMvc.perform(get("/api/customers/{id}", TestCustomers.CUSTOMER_ID))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.customerId").value(TestCustomers.CUSTOMER_ID));

        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isConflict());
    }

    @Test
    void predictionIsPersistedEndToEnd() throws Exception {
        mockMvc.perform(post("/api/customers")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(TestCustomers.validRequest())))
                .andExpect(status().isCreated());

        when(mlClient.predict(any())).thenReturn(new MlPredictionResponse(
                "ml-request-1",
                new BigDecimal("0.8234"),
                true,
                new BigDecimal("0.3900"),
                "lightgbm-tuned-v1"
        ));

        MvcResult result = mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"" + TestCustomers.CUSTOMER_ID + "\"}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.churnProbability").value(0.8234))
                .andReturn();

        long requestId = objectMapper.readTree(result.getResponse().getContentAsString())
                .get("requestId").asLong();

        assertThat(predictionRequestRepository.count()).isEqualTo(1);
        assertThat(predictionRepository.count()).isEqualTo(1);

        mockMvc.perform(get("/api/predictions/{id}", requestId))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.customerId").value(TestCustomers.CUSTOMER_ID))
                .andExpect(jsonPath("$.modelVersion").value("lightgbm-tuned-v1"));
    }

    @Test
    void predictionForUnknownCustomerReturns404() throws Exception {
        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"UNKNOWN\"}"))
                .andExpect(status().isNotFound());
    }
}
