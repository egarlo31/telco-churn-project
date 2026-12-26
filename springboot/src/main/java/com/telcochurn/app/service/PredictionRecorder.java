package com.telcochurn.app.service;

import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.entity.Customer;
import com.telcochurn.app.entity.Prediction;
import com.telcochurn.app.entity.PredictionRequest;
import com.telcochurn.app.repository.PredictionRepository;
import com.telcochurn.app.repository.PredictionRequestRepository;
import java.math.BigDecimal;
import java.math.RoundingMode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Persists a prediction request snapshot and its result atomically.
 *
 * <p>This is a separate bean so that {@link PredictionService} can call the
 * ML service without holding a database transaction (and a pooled
 * connection) open; the {@code @Transactional} proxy only applies to calls
 * that cross a bean boundary.</p>
 */
@Component
public class PredictionRecorder {

    private static final Logger log = LoggerFactory.getLogger(PredictionRecorder.class);

    private final PredictionRequestRepository predictionRequestRepository;
    private final PredictionRepository predictionRepository;

    public PredictionRecorder(
            PredictionRequestRepository predictionRequestRepository,
            PredictionRepository predictionRepository
    ) {
        this.predictionRequestRepository = predictionRequestRepository;
        this.predictionRepository = predictionRepository;
    }

    @Transactional
    public PredictionResponseDto record(Customer customer, MlPredictionResponse mlResponse) {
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
}
