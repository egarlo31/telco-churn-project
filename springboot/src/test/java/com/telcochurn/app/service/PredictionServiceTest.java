package com.telcochurn.app.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.dto.PredictionRequestDto;
import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.entity.Prediction;
import com.telcochurn.app.entity.PredictionRequest;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.repository.PredictionRepository;
import com.telcochurn.app.repository.PredictionRequestRepository;
import com.telcochurn.app.support.TestCustomers;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PredictionServiceTest {

    @Mock
    private CustomerService customerService;

    @Mock
    private MlClient mlClient;

    @Mock
    private PredictionRequestRepository predictionRequestRepository;

    @Mock
    private PredictionRepository predictionRepository;

    @InjectMocks
    private PredictionService predictionService;

    private MlPredictionResponse mlResponse() {
        return new MlPredictionResponse(
                "ml-request-1",
                new BigDecimal("0.7894113722556443"),
                true,
                new BigDecimal("0.3900"),
                "lightgbm-tuned-v1"
        );
    }

    @Test
    void predictCallsMlAndPersistsBothEntities() {
        Customer customer = TestCustomers.validCustomer();
        when(customerService.getEntity(TestCustomers.CUSTOMER_ID)).thenReturn(customer);
        when(mlClient.predict(any())).thenReturn(mlResponse());
        when(predictionRequestRepository.save(any(PredictionRequest.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));
        when(predictionRepository.save(any(Prediction.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        PredictionResponseDto response = predictionService.predict(
                new PredictionRequestDto(TestCustomers.CUSTOMER_ID, null)
        );

        assertThat(response.customerId()).isEqualTo(TestCustomers.CUSTOMER_ID);
        assertThat(response.churnProbability()).isEqualByComparingTo("0.7894");
        assertThat(response.churnProbability().scale()).isEqualTo(4);
        assertThat(response.churnPrediction()).isTrue();
        assertThat(response.decisionThreshold()).isEqualByComparingTo("0.3900");
        assertThat(response.modelVersion()).isEqualTo("lightgbm-tuned-v1");

        ArgumentCaptor<Prediction> predictionCaptor = ArgumentCaptor.forClass(Prediction.class);
        verify(predictionRepository).save(predictionCaptor.capture());
        assertThat(predictionCaptor.getValue().getChurnPrediction()).isEqualTo("Yes");
        assertThat(predictionCaptor.getValue().getMlRequestId()).isEqualTo("ml-request-1");
    }

    @Test
    void predictDoesNotPersistWhenMlFails() {
        when(customerService.getEntity(TestCustomers.CUSTOMER_ID))
                .thenReturn(TestCustomers.validCustomer());
        when(mlClient.predict(any())).thenThrow(new MlServiceException("down", null));

        assertThatThrownBy(() ->
                predictionService.predict(new PredictionRequestDto(TestCustomers.CUSTOMER_ID, null))
        ).isInstanceOf(MlServiceException.class);

        verify(predictionRequestRepository, never()).save(any());
        verify(predictionRepository, never()).save(any());
    }

    @Test
    void predictFailsForUnknownCustomer() {
        when(customerService.getEntity("UNKNOWN"))
                .thenThrow(new ResourceNotFoundException("Customer not found: UNKNOWN"));

        assertThatThrownBy(() ->
                predictionService.predict(new PredictionRequestDto("UNKNOWN", null))
        ).isInstanceOf(ResourceNotFoundException.class);

        verify(mlClient, never()).predict(any());
    }

    @Test
    void getLatestThrowsWhenRequestMissing() {
        when(predictionRequestRepository.findById(99L)).thenReturn(java.util.Optional.empty());

        assertThatThrownBy(() -> predictionService.getLatest(99L))
                .isInstanceOf(ResourceNotFoundException.class);
    }
}
