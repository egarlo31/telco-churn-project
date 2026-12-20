package com.telcochurn.app.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.telcochurn.app.dto.PredictionRequestDto;
import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.MlTimeoutException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.service.PredictionService;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@AutoConfigureMockMvc(addFilters = false) // authentication is covered by SecurityIntegrationTest
@WebMvcTest(PredictionController.class)
class PredictionControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @MockitoBean
    private PredictionService predictionService;

    private PredictionResponseDto response() {
        return new PredictionResponseDto(
                10L,
                20L,
                "TEST-001",
                new BigDecimal("0.8234"),
                true,
                new BigDecimal("0.3900"),
                "lightgbm-tuned-v1",
                Instant.parse("2026-01-01T00:00:00Z")
        );
    }

    @Test
    void predictReturns201() throws Exception {
        when(predictionService.predict(any())).thenReturn(response());

        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(
                                new PredictionRequestDto("TEST-001", null))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.requestId").value(10))
                .andExpect(jsonPath("$.churnPrediction").value(true))
                .andExpect(jsonPath("$.modelVersion").value("lightgbm-tuned-v1"));
    }

    @Test
    void predictRejectsInvalidThreshold() throws Exception {
        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"TEST-001\",\"decisionThreshold\":1.5}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void predictReturns404ForUnknownCustomer() throws Exception {
        when(predictionService.predict(any()))
                .thenThrow(new ResourceNotFoundException("Customer not found"));

        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"UNKNOWN\"}"))
                .andExpect(status().isNotFound());
    }

    @Test
    void predictReturns502WhenMlFails() throws Exception {
        when(predictionService.predict(any()))
                .thenThrow(new MlServiceException("ML service is unreachable.", null));

        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"TEST-001\"}"))
                .andExpect(status().isBadGateway());
    }

    @Test
    void predictReturns504WhenMlTimesOut() throws Exception {
        when(predictionService.predict(any()))
                .thenThrow(new MlTimeoutException("ML service timed out.", null));

        mockMvc.perform(post("/api/predictions")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"customerId\":\"TEST-001\"}"))
                .andExpect(status().isGatewayTimeout());
    }

    @Test
    void getLatestReturnsPrediction() throws Exception {
        when(predictionService.getLatest(10L)).thenReturn(response());

        mockMvc.perform(get("/api/predictions/{id}", 10L))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.predictionId").value(20));
    }
}
