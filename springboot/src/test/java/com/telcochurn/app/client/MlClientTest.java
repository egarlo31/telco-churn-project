package com.telcochurn.app.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import com.telcochurn.app.config.MlServiceProperties;
import com.telcochurn.app.dto.ml.MlPredictionRequest;
import com.telcochurn.app.dto.ml.MlPredictionResponse;
import com.telcochurn.app.exception.InvalidRequestException;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.MlTimeoutException;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

/**
 * Exercises {@link MlClient} against a real local HTTP server, so the JSON
 * contract, timeout configuration and error translation are all tested.
 */
class MlClientTest {

    private HttpServer server;
    private MlClient mlClient;
    private volatile int responseStatus;
    private volatile String responseBody;
    private volatile long responseDelayMillis;
    private volatile String lastRequestBody;

    private MlPredictionRequest request() {
        return new MlPredictionRequest(
                "Male", (short) 0, "Yes", "No", 12, "Yes", "No", "Fiber optic",
                "No", "Yes", "No", "No", "Yes", "No", "Month-to-month", "Yes",
                "Electronic check", new BigDecimal("79.50"), new BigDecimal("954.00"),
                new BigDecimal("0.39")
        );
    }

    private MlClient clientWithTimeouts(Duration connect, Duration read) {
        return new MlClient(
                RestClient.builder(),
                new MlServiceProperties(
                        "http://127.0.0.1:" + server.getAddress().getPort(),
                        connect,
                        read
                )
        );
    }

    @BeforeEach
    void setUp() throws IOException {
        responseStatus = 200;
        responseBody = "{}";
        responseDelayMillis = 0;

        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/predict", this::handle);
        server.start();

        mlClient = clientWithTimeouts(Duration.ofSeconds(1), Duration.ofSeconds(2));
    }

    private void handle(HttpExchange exchange) throws IOException {
        lastRequestBody = new String(
                exchange.getRequestBody().readAllBytes(),
                StandardCharsets.UTF_8
        );
        if (responseDelayMillis > 0) {
            try {
                Thread.sleep(responseDelayMillis);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        }
        byte[] body = responseBody.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(responseStatus, body.length);
        exchange.getResponseBody().write(body);
        exchange.close();
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void predictSendsRawFeatureNamesAndDeserializesResponse() {
        responseBody = """
                {
                  "request_id": "ml-1",
                  "churn_probability": 0.8234,
                  "churn_prediction": true,
                  "decision_threshold": 0.39,
                  "model_version": "lightgbm-tuned-v1"
                }
                """;

        MlPredictionResponse response = mlClient.predict(request());

        assertThat(response.requestId()).isEqualTo("ml-1");
        assertThat(response.churnProbability()).isEqualByComparingTo("0.8234");
        assertThat(response.churnPrediction()).isTrue();
        assertThat(response.decisionThreshold()).isEqualByComparingTo("0.39");

        // The ML service expects the original dataset column names.
        assertThat(lastRequestBody)
                .contains("\"SeniorCitizen\":0")
                .contains("\"MonthlyCharges\":79.50")
                .contains("\"decision_threshold\":0.39");
    }

    @Test
    void predictWrapsServerErrors() {
        responseStatus = 500;
        responseBody = "{\"detail\":\"boom\"}";

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(MlServiceException.class)
                .isNotInstanceOf(MlTimeoutException.class)
                .hasMessageContaining("returned an error");
    }

    @Test
    void predictMapsRejectedCustomerDataToInvalidRequest() {
        responseStatus = 422;
        responseBody = "{\"detail\":[]}";

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(InvalidRequestException.class)
                .hasMessageContaining("Correct the customer");
    }

    @Test
    void predictMapsReadTimeoutToMlTimeoutException() {
        responseDelayMillis = 2000;
        MlClient shortTimeoutClient = clientWithTimeouts(
                Duration.ofSeconds(1), Duration.ofMillis(200)
        );

        assertThatThrownBy(() -> shortTimeoutClient.predict(request()))
                .isInstanceOf(MlTimeoutException.class)
                .hasMessageContaining("timed out");
    }

    @Test
    void predictMapsUnreachableServiceToMlServiceException() throws IOException {
        int freePort;
        try (ServerSocket socket = new ServerSocket(0)) {
            freePort = socket.getLocalPort();
        }
        MlClient unreachable = new MlClient(
                RestClient.builder(),
                new MlServiceProperties(
                        "http://127.0.0.1:" + freePort,
                        Duration.ofMillis(200),
                        Duration.ofMillis(200)
                )
        );

        assertThatThrownBy(() -> unreachable.predict(request()))
                .isInstanceOf(MlServiceException.class)
                .isNotInstanceOf(MlTimeoutException.class);
    }

    @Test
    void predictRejectsMalformedResponse() {
        responseBody = "this is not json";

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(MlServiceException.class);
    }

    @Test
    void predictRejectsIncompleteResponse() {
        responseBody = "{\"request_id\":\"ml-1\"}";

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(MlServiceException.class)
                .hasMessageContaining("incomplete");
    }

    @Test
    void predictRejectsResponseWithoutChurnPrediction() {
        responseBody = """
                {
                  "request_id": "ml-1",
                  "churn_probability": 0.8234,
                  "decision_threshold": 0.39,
                  "model_version": "lightgbm-tuned-v1"
                }
                """;

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(MlServiceException.class)
                .hasMessageContaining("incomplete");
    }

    @Test
    void predictRejectsNullChurnPrediction() {
        responseBody = """
                {
                  "request_id": "ml-1",
                  "churn_probability": 0.8234,
                  "churn_prediction": null,
                  "decision_threshold": 0.39,
                  "model_version": "lightgbm-tuned-v1"
                }
                """;

        assertThatThrownBy(() -> mlClient.predict(request()))
                .isInstanceOf(MlServiceException.class)
                .hasMessageContaining("incomplete");
    }
}
