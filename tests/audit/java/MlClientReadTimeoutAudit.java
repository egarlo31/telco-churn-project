import com.sun.net.httpserver.HttpServer;
import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.config.MlServiceProperties;
import com.telcochurn.app.dto.ml.MlPredictionRequest;
import com.telcochurn.app.exception.MlServiceException;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/** Independent audit of the Spring Boot -> FastAPI HTTP read timeout. */
public final class MlClientReadTimeoutAudit {

    private static void log(String message) {
        System.out.println(message);
        System.out.flush();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/predict", exchange -> {
            try {
                Thread.sleep(3000);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
            byte[] body = "{\"request_id\":\"x\",\"churn_probability\":0.5,"
                    .concat("\"churn_prediction\":false,\"decision_threshold\":0.39,")
                    .concat("\"model_version\":\"audit\"}")
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
        log("server started on port " + server.getAddress().getPort());

        MlClient client = new MlClient(
                org.springframework.web.client.RestClient.builder(),
                new MlServiceProperties(
                        "http://127.0.0.1:" + server.getAddress().getPort(),
                        Duration.ofSeconds(1),
                        Duration.ofMillis(500)
                )
        );

        MlPredictionRequest request = new MlPredictionRequest(
                "Male", (short) 0, "Yes", "No", 12, "Yes", "No", "Fiber optic",
                "No", "Yes", "No", "No", "Yes", "No", "Month-to-month", "Yes",
                "Electronic check", new BigDecimal("79.50"), new BigDecimal("954.00"),
                new BigDecimal("0.39")
        );

        log("sending request with 500 ms read timeout against a 3 s response");
        long start = System.nanoTime();
        boolean passed = false;
        try {
            client.predict(request);
            log("FAIL: expected a timeout exception");
        } catch (MlServiceException exception) {
            long elapsedMs = (System.nanoTime() - start) / 1_000_000;
            String cause = exception.getCause() == null
                    ? "null" : exception.getCause().getClass().getName();
            boolean timeoutCause = cause.contains("ResourceAccess");
            boolean fastEnough = elapsedMs < 2000;
            log((timeoutCause ? "PASS" : "FAIL") + ": cause is " + cause);
            log((fastEnough ? "PASS" : "FAIL") + ": aborted after " + elapsedMs
                    + " ms (read timeout 500 ms, server delay 3000 ms)");
            passed = timeoutCause && fastEnough;
        } catch (Exception exception) {
            long elapsedMs = (System.nanoTime() - start) / 1_000_000;
            log("FAIL: read timeout surfaced as " + exception.getClass().getName()
                    + " instead of MlServiceException (aborted after "
                    + elapsedMs + " ms)");
            Throwable root = exception;
            while (root.getCause() != null) {
                root = root.getCause();
            }
            log("      root cause: " + root.getClass().getName() + ": " + root.getMessage());
        }
        server.stop(0);
        System.exit(passed ? 0 : 1);
    }
}
