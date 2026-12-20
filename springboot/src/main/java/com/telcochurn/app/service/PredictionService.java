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
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PredictionService {

    private static final Logger log = LoggerFactory.getLogger(PredictionService.class);

    private final CustomerService customerService;
    private final MlClient mlClient;
    private final PredictionRequestRepository predictionRequestRepository;
    private final PredictionRepository predictionRepository;

    public PredictionService(
            CustomerService customerService,
            MlClient mlClient,
            PredictionRequestRepository predictionRequestRepository,
            PredictionRepository predictionRepository
    ) {
        this.customerService = customerService;
        this.mlClient = mlClient;
        this.predictionRequestRepository = predictionRequestRepository;
        this.predictionRepository = predictionRepository;
    }

    /**
     * Calls the inference service and persists the request snapshot and the
     * result in one transaction.
     *
     * <p>The external call happens before any write. If the ML service fails,
     * nothing is stored, so there are no orphan requests. The trade-off is
     * that the database transaction stays open during the HTTP call; for this
     * single-customer workload that is acceptable, and it keeps the write path
     * atomic without an outbox.</p>
     */
    @Transactional
    public PredictionResponseDto predict(PredictionRequestDto request) {
        Customer customer = customerService.getEntity(request.customerId());

        MlPredictionResponse mlResponse = mlClient.predict(
                MlMapper.toMlRequest(customer, request.decisionThreshold())
        );

        PredictionRequest savedRequest = predictionRequestRepository.save(
                PredictionRequest.fromCustomer(customer)
        );

        // NUMERIC(5,4) in PostgreSQL rounds on write; round explicitly so the
        // POST response and a later GET return exactly the same values.
        BigDecimal churnProbability = mlResponse.churnProbability()
                .setScale(4, RoundingMode.HALF_UP);
        BigDecimal decisionThreshold = mlResponse.decisionThreshold()
                .setScale(4, RoundingMode.HALF_UP);

        Prediction prediction = new Prediction();
        prediction.setRequestId(savedRequest.getRequestId());
        prediction.setChurnPrediction(mlResponse.churnPrediction() ? "Yes" : "No");
        prediction.setChurnProbability(churnProbability);
        prediction.setDecisionThreshold(decisionThreshold);
        prediction.setModelVersion(mlResponse.modelVersion());
        prediction.setMlRequestId(mlResponse.requestId());

        Prediction savedPrediction = predictionRepository.save(prediction);

        log.info(
                "Prediction persisted: customer={} requestId={} predictionId={} probability={}",
                customer.getCustomerId(),
                savedRequest.getRequestId(),
                savedPrediction.getPredictionId(),
                savedPrediction.getChurnProbability()
        );

        return new PredictionResponseDto(
                savedRequest.getRequestId(),
                savedPrediction.getPredictionId(),
                customer.getCustomerId(),
                savedPrediction.getChurnProbability(),
                "Yes".equals(savedPrediction.getChurnPrediction()),
                savedPrediction.getDecisionThreshold(),
                savedPrediction.getModelVersion(),
                savedPrediction.getCreatedAt()
        );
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
