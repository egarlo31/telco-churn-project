package com.telcochurn.app.client;

import com.telcochurn.app.config.MlServiceProperties;
import com.telcochurn.app.dto.ml.MlPredictionRequest;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.exception.InvalidRequestException;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.MlTimeoutException;
import java.net.SocketTimeoutException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

/**
 * HTTP client for the FastAPI inference service.
 *
 * <p>Failure mapping:</p>
 * <ul>
 *   <li>connect/read timeout -&gt; {@link MlTimeoutException} (HTTP 504)</li>
 *   <li>unreachable service, upstream error or malformed payload -&gt;
 *       {@link MlServiceException} (HTTP 502)</li>
 * </ul>
 */
@Component
public class MlClient {

    private static final Logger log = LoggerFactory.getLogger(MlClient.class);

    private final RestClient restClient;

    public MlClient(RestClient.Builder builder, MlServiceProperties properties) {
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(Math.toIntExact(properties.connectTimeout().toMillis()));
        requestFactory.setReadTimeout(Math.toIntExact(properties.readTimeout().toMillis()));

        this.restClient = builder
                .baseUrl(properties.baseUrl())
                .requestFactory(requestFactory)
                .build();
    }

    public MlPredictionResponse predict(MlPredictionRequest request) {
        MlPredictionResponse response;
        try {
            response = restClient.post()
                    .uri("/predict")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(MlPredictionResponse.class);
        } catch (RestClientResponseException exception) {
            log.error(
                    "ML service returned status {}: {}",
                    exception.getStatusCode().value(),
                    exception.getResponseBodyAsString()
            );
            // The service is healthy but rejects the stored attributes, e.g.
            // customers saved before the current validation rules existed.
            if (exception.getStatusCode().value() == HttpStatus.UNPROCESSABLE_ENTITY.value()) {
                throw new InvalidRequestException(
                        "The model rejected the stored customer data. Correct the customer and retry."
                );
            }
            throw new MlServiceException("ML service returned an error.", exception);
        } catch (RestClientException exception) {
            // Timeouts can surface as a plain RestClientException while the
            // response is being extracted, so inspect the whole cause chain.
            if (isTimeout(exception)) {
                log.error("ML service timed out: {}", exception.getMessage());
                throw new MlTimeoutException("ML service timed out.", exception);
            }
            log.error("ML service call failed: {}", exception.getMessage());
            throw new MlServiceException("ML service call failed.", exception);
        }

        if (response == null
                || response.churnProbability() == null
                || response.churnPrediction() == null
                || response.decisionThreshold() == null
                || response.modelVersion() == null) {
            throw new MlServiceException("ML service returned an incomplete response.", null);
        }

        return response;
    }

    static boolean isTimeout(Throwable throwable) {
        Throwable current = throwable;
        while (current != null) {
            if (current instanceof SocketTimeoutException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }
}
