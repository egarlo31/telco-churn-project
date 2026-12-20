package com.telcochurn.app.exception;

/** Raised when the FastAPI inference service does not answer in time (HTTP 504). */
public class MlTimeoutException extends MlServiceException {

    public MlTimeoutException(String message, Throwable cause) {
        super(message, cause);
    }
}
