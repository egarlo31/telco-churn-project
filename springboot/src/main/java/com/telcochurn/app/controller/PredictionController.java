package com.telcochurn.app.controller;

import com.telcochurn.app.dto.PredictionRequestDto;
import com.telcochurn.app.dto.PredictionResponseDto;
import com.telcochurn.app.service.PredictionService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/predictions")
public class PredictionController {

    private final PredictionService predictionService;

    public PredictionController(PredictionService predictionService) {
        this.predictionService = predictionService;
    }

    @PostMapping
    public ResponseEntity<PredictionResponseDto> predict(
            @Valid @RequestBody PredictionRequestDto request
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(predictionService.predict(request));
    }

    @GetMapping("/{requestId}")
    public PredictionResponseDto getLatest(@PathVariable Long requestId) {
        return predictionService.getLatest(requestId);
    }
}
