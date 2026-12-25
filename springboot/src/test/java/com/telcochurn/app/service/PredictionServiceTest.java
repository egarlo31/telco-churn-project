package com.telcochurn.app.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.dto.PredictionRequestDto;
import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.repository.PredictionRepository;
import com.telcochurn.app.repository.PredictionRequestRepository;
import com.telcochurn.app.support.TestCustomers;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.transaction.annotation.Transactional;

@ExtendWith(MockitoExtension.class)
class PredictionServiceTest {

    @Mock
    private CustomerService customerService;

    @Mock
    private MlClient mlClient;

    @Mock
    private PredictionRecorder predictionRecorder;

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
    void predictCallsMlThenDelegatesPersistenceToRecorder() {
        Customer customer = TestCustomers.validCustomer();
        MlPredictionResponse ml = mlResponse();
        PredictionResponseDto expected = new PredictionResponseDto(
                1L, 2L, TestCustomers.CUSTOMER_ID, new BigDecimal("0.7894"), true,
                new BigDecimal("0.3900"), "lightgbm-tuned-v1", null
        );
        when(customerService.getEntity(TestCustomers.CUSTOMER_ID)).thenReturn(customer);
        when(mlClient.predict(any())).thenReturn(ml);
        when(predictionRecorder.record(customer, ml)).thenReturn(expected);

        PredictionResponseDto response = predictionService.predict(
                new PredictionRequestDto(TestCustomers.CUSTOMER_ID, null)
        );

        assertThat(response).isSameAs(expected);
        InOrder order = inOrder(mlClient, predictionRecorder);
        order.verify(mlClient).predict(any());
        order.verify(predictionRecorder).record(customer, ml);
    }

    @Test
    void predictIsNotTransactional() throws NoSuchMethodException {
        // The ML call must not hold a database connection open.
        assertThat(PredictionService.class.getMethod("predict", PredictionRequestDto.class)
                .isAnnotationPresent(Transactional.class)).isFalse();
        assertThat(PredictionService.class.isAnnotationPresent(Transactional.class)).isFalse();
    }

    @Test
    void predictDoesNotPersistWhenMlFails() {
        when(customerService.getEntity(TestCustomers.CUSTOMER_ID))
                .thenReturn(TestCustomers.validCustomer());
        when(mlClient.predict(any())).thenThrow(new MlServiceException("down", null));

        assertThatThrownBy(() ->
                predictionService.predict(new PredictionRequestDto(TestCustomers.CUSTOMER_ID, null))
        ).isInstanceOf(MlServiceException.class);

        verify(predictionRecorder, never()).record(any(), any());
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
