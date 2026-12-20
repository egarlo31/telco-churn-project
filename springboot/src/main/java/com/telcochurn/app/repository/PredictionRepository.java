package com.telcochurn.app.repository;

import com.telcochurn.app.entity.Prediction;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PredictionRepository extends JpaRepository<Prediction, Long> {

    Optional<Prediction> findTopByRequestIdOrderByPredictionIdDesc(Long requestId);
}
