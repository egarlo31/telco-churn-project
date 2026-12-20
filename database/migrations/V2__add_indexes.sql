-- V2: indexes supporting the operational query patterns.

-- Find all prediction requests for a customer (API and FK lookups).
CREATE INDEX idx_prediction_requests_customer_id
    ON prediction_requests (customer_id);

-- Recent activity dashboards and retention exports.
CREATE INDEX idx_prediction_requests_created_at
    ON prediction_requests (created_at DESC);

-- Fetch the predictions produced by a request.
CREATE INDEX idx_predictions_request_id
    ON predictions (request_id);

-- Recent predictions and time-based reporting.
CREATE INDEX idx_predictions_created_at
    ON predictions (created_at DESC);
