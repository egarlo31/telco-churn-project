package com.telcochurn.app.service;

import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.dto.PredictionRequestDto;
import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.entity.Prediction;
import com.telcochurn.app.entity.PredictionRequest;
import com.telcochurn.app.exception.ResourceNotFoundException;
import com.telcochurn.app.mapper.MlMapper;
import com.telcochurn.app.repository.PredictionRepository;
import com.telcochurn.app.repository.PredictionRequestRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PredictionService {

    private final CustomerService customerService;
    private final MlClient mlClient;
    private final PredictionRecorder predictionRecorder;
    private final PredictionRequestRepository predictionRequestRepository;
    private final PredictionRepository predictionRepository;

    public PredictionService(
            CustomerService customerService,
            MlClient mlClient,
            PredictionRecorder predictionRecorder,
            PredictionRequestRepository predictionRequestRepository,
            PredictionRepository predictionRepository
    ) {
        this.customerService = customerService;
        this.mlClient = mlClient;
        this.predictionRecorder = predictionRecorder;
        this.predictionRequestRepository = predictionRequestRepository;
        this.predictionRepository = predictionRepository;
    }

    /**
     * Calls the inference service and then persists the request snapshot and
     * the result in one short transaction ({@link PredictionRecorder}).
     *
     * <p>The external call runs outside any transaction, so slow ML responses
     * never hold a database connection. If the ML service fails nothing is
     * stored, so there are no orphan requests. The customer snapshot is read
     * before the call; a concurrent update between the read and the write is
     * therefore recorded as the version that was scored.</p>
     */
    public PredictionResponseDto predict(PredictionRequestDto request) {
        Customer customer = customerService.getEntity(request.customerId());

        MlPredictionResponse mlResponse = mlClient.predict(
                MlMapper.toMlRequest(customer, request.decisionThreshold())
        );

        return predictionRecorder.record(customer, mlResponse);
    }

    @Transactional(readOnly = true)
    public PredictionResponseDto getLatest(Long requestId) {
        PredictionRequest request = predictionRequestRepository.findById(requestId)
                .orElseThrow(() -> new ResourceNotFoundException(
                        "Prediction request not found: " + requestId
                ));

        Prediction prediction = predictionRepository
                .findTopByRequestIdOrderByPredictionIdDesc(requestId)
                .orElseThrow(() -> new ResourceNotFoundException(
                        "No prediction stored for request: " + requestId
                ));

        return new PredictionResponseDto(
                request.getRequestId(),
                prediction.getPredictionId(),
                request.getCustomerId(),
                prediction.getChurnProbability(),
                "Yes".equals(prediction.getChurnPrediction()),
                prediction.getDecisionThreshold(),
                prediction.getModelVersion(),
                prediction.getCreatedAt()
        );
    }
}
