package com.telcochurn.app.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Connection settings for the FastAPI inference service.
 *
 * @param baseUrl        service root, e.g. http://localhost:8000
 * @param connectTimeout TCP connect timeout
 * @param readTimeout    response read timeout
 */
@ConfigurationProperties(prefix = "ml.service")
public record MlServiceProperties(
        String baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {
}
