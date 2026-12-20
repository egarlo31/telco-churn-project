import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import com.telcochurn.app.client.MlClient;
import com.telcochurn.app.config.MlServiceProperties;
import com.telcochurn.app.dto.ml.MlPredictionRequest;
import com.telcochurn.app.exception.MlServiceException;
import com.telcochurn.app.exception.MlTimeoutException;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;

/**
 * Independent audit of the remediated Spring Boot -> FastAPI failure contract:
 *
 * <ul>
 *   <li>read timeout -&gt; MlTimeoutException (HTTP 504)</li>
 *   <li>unreachable service -&gt; MlServiceException, not a timeout (HTTP 502)</li>
 *   <li>malformed upstream body -&gt; MlServiceException (HTTP 502)</li>
 * </ul>
 */
public final class MlClientTimeoutContractAudit {

    private static int failures = 0;
    private static volatile String mode = "ok";

    private static void check(String name, boolean condition, String detail) {
        System.out.println((condition ? "PASS  " : "FAIL  ") + name + " - " + detail);
        if (!condition) {
            failures++;
        }
    }

    private static MlPredictionRequest request() {
        return new MlPredictionRequest(
                "Male", (short) 0, "Yes", "No", 12, "Yes", "No", "Fiber optic",
                "No", "Yes", "No", "No", "Yes", "No", "Month-to-month", "Yes",
                "Electronic check", new BigDecimal("79.50"), new BigDecimal("954.00"),
                new BigDecimal("0.39")
        );
    }

    private static void handle(HttpExchange exchange) throws IOException {
        if ("slow".equals(mode)) {
            try {
                Thread.sleep(2000);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
        }
        String payload = "malformed".equals(mode)
                ? "not-json"
                : """
                  {"request_id":"x","churn_probability":0.5,"churn_prediction":false,
                   "decision_threshold":0.39,"model_version":"audit"}
                  """;
        byte[] body = payload.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(200, body.length);
        exchange.getResponseBody().write(body);
        exchange.close();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/predict", MlClientTimeoutContractAudit::handle);
        server.start();

        String baseUrl = "http://127.0.0.1:" + server.getAddress().getPort();

        MlClient shortTimeoutClient = new MlClient(
                org.springframework.web.client.RestClient.builder(),
                new MlServiceProperties(baseUrl, Duration.ofSeconds(1), Duration.ofMillis(200))
        );
        MlClient normalClient = new MlClient(
                org.springframework.web.client.RestClient.builder(),
                new MlServiceProperties(baseUrl, Duration.ofSeconds(1), Duration.ofSeconds(2))
        );

        mode = "slow";
        long start = System.nanoTime();
        try {
            shortTimeoutClient.predict(request());
            check("read timeout", false, "no exception raised");
        } catch (MlTimeoutException exception) {
            long elapsedMs = (System.nanoTime() - start) / 1_000_000;
            check("read timeout", elapsedMs < 1500,
                    "MlTimeoutException after " + elapsedMs + " ms");
        } catch (Exception exception) {
            check("read timeout", false, "unexpected " + exception.getClass().getName());
        }

        mode = "malformed";
        try {
            normalClient.predict(request());
            check("malformed body", false, "no exception raised");
        } catch (MlServiceException exception) {
            check("malformed body", !(exception instanceof MlTimeoutException),
                    exception.getClass().getSimpleName());
        }

        int freePort;
        try (ServerSocket socket = new ServerSocket(0)) {
            freePort = socket.getLocalPort();
        }
        MlClient unreachableClient = new MlClient(
                org.springframework.web.client.RestClient.builder(),
                new MlServiceProperties(
                        "http://127.0.0.1:" + freePort,
                        Duration.ofMillis(300),
                        Duration.ofMillis(300)
                )
        );

        try {
            unreachableClient.predict(request());
            check("unreachable service", false, "no exception raised");
        } catch (MlServiceException exception) {
            check("unreachable service", !(exception instanceof MlTimeoutException),
                    exception.getClass().getSimpleName());
        }

        server.stop(0);
        System.out.println(failures == 0
                ? "Timeout contract audit passed."
                : "Timeout contract audit failed: " + failures + " check(s).");
        System.exit(failures == 0 ? 0 : 1);
    }
}
