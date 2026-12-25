package com.telcochurn.app.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.entity.Prediction;
import com.telcochurn.app.entity.PredictionRequest;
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
import org.springframework.transaction.annotation.Transactional;

@ExtendWith(MockitoExtension.class)
class PredictionRecorderTest {

    @Mock
    private PredictionRequestRepository predictionRequestRepository;

    @Mock
    private PredictionRepository predictionRepository;

    @InjectMocks
    private PredictionRecorder recorder;

    private MlPredictionResponse mlResponse(boolean churn) {
        return new MlPredictionResponse(
                "ml-request-1",
                new BigDecimal("0.7894113722556443"),
                churn,
                new BigDecimal("0.3900"),
                "lightgbm-tuned-v1"
        );
    }

    @Test
    void recordPersistsBothEntitiesAndRoundsValues() {
        Customer customer = TestCustomers.validCustomer();
        when(predictionRequestRepository.save(any(PredictionRequest.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));
        when(predictionRepository.save(any(Prediction.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        PredictionResponseDto response = recorder.record(customer, mlResponse(true));

        assertThat(response.customerId()).isEqualTo(TestCustomers.CUSTOMER_ID);
        assertThat(response.churnProbability()).isEqualByComparingTo("0.7894");
        assertThat(response.churnProbability().scale()).isEqualTo(4);
        assertThat(response.churnPrediction()).isTrue();
        assertThat(response.decisionThreshold()).isEqualByComparingTo("0.3900");
        assertThat(response.modelVersion()).isEqualTo("lightgbm-tuned-v1");

        ArgumentCaptor<Prediction> captor = ArgumentCaptor.forClass(Prediction.class);
        verify(predictionRepository).save(captor.capture());
        assertThat(captor.getValue().getChurnPrediction()).isEqualTo("Yes");
        assertThat(captor.getValue().getMlRequestId()).isEqualTo("ml-request-1");
    }

    @Test
    void recordStoresNoForNegativePrediction() {
        when(predictionRequestRepository.save(any(PredictionRequest.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));
        when(predictionRepository.save(any(Prediction.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        PredictionResponseDto response =
                recorder.record(TestCustomers.validCustomer(), mlResponse(false));

        assertThat(response.churnPrediction()).isFalse();
    }

    @Test
    void recordIsTransactional() throws NoSuchMethodException {
        assertThat(PredictionRecorder.class
                .getMethod("record", Customer.class, MlPredictionResponse.class)
                .isAnnotationPresent(Transactional.class)).isTrue();
    }
}
