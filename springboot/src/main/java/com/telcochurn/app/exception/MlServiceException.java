package com.telcochurn.app.exception;

/** Raised when the FastAPI inference service fails or is unreachable. */
public class MlServiceException extends RuntimeException {

    public MlServiceException(String message, Throwable cause) {
        super(message, cause);
    }
}
