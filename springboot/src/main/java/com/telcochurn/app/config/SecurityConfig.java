package com.telcochurn.app.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

/**
 * Minimal HTTP Basic authentication for the business API.
 *
 * <p>Limitations are documented in the README: a single static user, no
 * authorization roles beyond API_USER, no token rotation, and Basic
 * credentials are only safe over TLS.</p>
 */
@Configuration
public class SecurityConfig {

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public InMemoryUserDetailsManager userDetailsService(
            SecurityProperties properties,
            PasswordEncoder passwordEncoder
    ) {
        if (properties.password() == null || properties.password().isBlank()) {
            throw new IllegalStateException(
                    "APP_AUTH_PASSWORD must be set; refusing to start with an empty password."
            );
        }
        UserDetails user = User.builder()
                .username(properties.username())
                .password(passwordEncoder.encode(properties.password()))
                .roles("API_USER")
                .build();
        return new InMemoryUserDetailsManager(user);
    }

    @Bean
    public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session ->
                        session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/actuator/health", "/actuator/health/**", "/api/health")
                        .permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/**").hasRole("API_USER")
                        .requestMatchers("/api/**").hasRole("API_USER")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
