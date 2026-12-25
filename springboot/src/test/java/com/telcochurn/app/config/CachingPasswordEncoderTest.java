package com.telcochurn.app.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.password.PasswordEncoder;

class CachingPasswordEncoderTest {

    private final PasswordEncoder slow = mock(PasswordEncoder.class);
    private final PasswordEncoder encoder = new CachingPasswordEncoder(slow);

    @Test
    void verifiesACorrectPasswordOnlyOnce() {
        when(slow.matches("right", "hash")).thenReturn(true);

        assertThat(encoder.matches("right", "hash")).isTrue();
        assertThat(encoder.matches("right", "hash")).isTrue();

        verify(slow, times(1)).matches("right", "hash");
    }

    @Test
    void neverCachesFailuresAndStillRejectsThemAfterASuccess() {
        when(slow.matches("right", "hash")).thenReturn(true);
        encoder.matches("right", "hash");

        assertThat(encoder.matches("wrong", "hash")).isFalse();
        assertThat(encoder.matches("wrong", "hash")).isFalse();

        verify(slow, times(2)).matches("wrong", "hash");
    }

    @Test
    void doesNotReuseASuccessForAnotherStoredHash() {
        when(slow.matches("right", "hash")).thenReturn(true);
        encoder.matches("right", "hash");

        assertThat(encoder.matches("right", "other-hash")).isFalse();
    }
}
