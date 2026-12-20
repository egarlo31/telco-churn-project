package com.telcochurn.app.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Credentials for the single API user. Values come from the environment
 * (APP_AUTH_USERNAME / APP_AUTH_PASSWORD) and are never stored in the repository.
 */
@ConfigurationProperties(prefix = "app.security")
public record SecurityProperties(String username, String password) {
}
