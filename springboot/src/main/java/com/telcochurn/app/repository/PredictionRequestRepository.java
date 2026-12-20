package com.telcochurn.app.repository;

import com.telcochurn.app.entity.PredictionRequest;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PredictionRequestRepository extends JpaRepository<PredictionRequest, Long> {
}
