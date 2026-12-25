package com.telcochurn.app.config;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.crypto.password.PasswordEncoder;

/**
 * Remembers the last successful verification of a slow password encoder.
 *
 * <p>The API is stateless, so HTTP Basic verifies the password on every
 * request and BCrypt (about 50 ms by design) dominated the latency of every
 * endpoint. Only successes are remembered: a wrong password always pays the
 * full BCrypt cost, so brute force is not made any cheaper.</p>
 *
 * <p>The password itself is not kept, only an HMAC under a random key that
 * lives as long as the process. One entry is enough for the single API
 * user.</p>
 */
class CachingPasswordEncoder implements PasswordEncoder {

    private static final String HMAC = "HmacSHA256";

    private record Verified(String encodedPassword, byte[] digest) {
    }

    private final PasswordEncoder delegate;
    private final SecretKeySpec key;
    private volatile Verified lastVerified;

    CachingPasswordEncoder(PasswordEncoder delegate) {
        this.delegate = delegate;
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        this.key = new SecretKeySpec(secret, HMAC);
    }

    @Override
    public String encode(CharSequence rawPassword) {
        return delegate.encode(rawPassword);
    }

    @Override
    public boolean matches(CharSequence rawPassword, String encodedPassword) {
        if (rawPassword == null || encodedPassword == null) {
            return delegate.matches(rawPassword, encodedPassword);
        }
        byte[] digest = digest(rawPassword);
        Verified verified = lastVerified;
        if (verified != null
                && verified.encodedPassword().equals(encodedPassword)
                && MessageDigest.isEqual(verified.digest(), digest)) {
            return true;
        }
        boolean matches = delegate.matches(rawPassword, encodedPassword);
        if (matches) {
            lastVerified = new Verified(encodedPassword, digest);
        }
        return matches;
    }

    @Override
    public boolean upgradeEncoding(String encodedPassword) {
        return delegate.upgradeEncoding(encodedPassword);
    }

    private byte[] digest(CharSequence rawPassword) {
        try {
            Mac mac = Mac.getInstance(HMAC);
            mac.init(key);
            return mac.doFinal(rawPassword.toString().getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException exception) {
            throw new IllegalStateException(HMAC + " is not available.", exception);
        }
    }
}
