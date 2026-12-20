-- V1: core schema for the Telco Churn platform.
-- Flyway applies this migration automatically when the Spring Boot
-- application starts. Do not create these tables manually as well.

-- Stores the original customer attributes used by the churn system.
CREATE TABLE customers (
    customer_id VARCHAR(50) PRIMARY KEY,

    gender VARCHAR(10) NOT NULL
        CONSTRAINT ck_customers_gender
        CHECK (gender IN ('Male', 'Female')),

    -- SeniorCitizen comes from the original dataset as a binary numeric field.
    senior_citizen SMALLINT NOT NULL
        CONSTRAINT ck_customers_senior_citizen
        CHECK (senior_citizen IN (0, 1)),

    partner VARCHAR(3) NOT NULL
        CONSTRAINT ck_customers_partner
        CHECK (partner IN ('Yes', 'No')),

    dependents VARCHAR(3) NOT NULL
        CONSTRAINT ck_customers_dependents
        CHECK (dependents IN ('Yes', 'No')),

    phone_service VARCHAR(3) NOT NULL
        CONSTRAINT ck_customers_phone_service
        CHECK (phone_service IN ('Yes', 'No')),

    multiple_lines VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_multiple_lines
        CHECK (multiple_lines IN ('Yes', 'No', 'No phone service')),

    internet_service VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_internet_service
        CHECK (internet_service IN ('Fiber optic', 'DSL', 'No')),

    online_security VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_online_security
        CHECK (online_security IN ('Yes', 'No', 'No internet service')),

    online_backup VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_online_backup
        CHECK (online_backup IN ('Yes', 'No', 'No internet service')),

    device_protection VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_device_protection
        CHECK (device_protection IN ('Yes', 'No', 'No internet service')),

    tech_support VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_tech_support
        CHECK (tech_support IN ('Yes', 'No', 'No internet service')),

    streaming_tv VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_streaming_tv
        CHECK (streaming_tv IN ('Yes', 'No', 'No internet service')),

    streaming_movies VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_streaming_movies
        CHECK (streaming_movies IN ('Yes', 'No', 'No internet service')),

    contract VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_contract
        CHECK (contract IN ('Month-to-month', 'Two year', 'One year')),

    paperless_billing VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_paperless_billing
        CHECK (paperless_billing IN ('Yes', 'No')),

    payment_method VARCHAR(50) NOT NULL
        CONSTRAINT ck_customers_payment_method
        CHECK (payment_method IN (
            'Electronic check',
            'Mailed check',
            'Bank transfer (automatic)',
            'Credit card (automatic)'
        )),

    tenure INTEGER NOT NULL
        CONSTRAINT ck_customers_tenure_nonnegative
        CHECK (tenure >= 0),

    monthly_charges DECIMAL(10, 2) NOT NULL
        CONSTRAINT ck_customers_monthly_charges_nonnegative
        CHECK (monthly_charges >= 0),

    total_charges DECIMAL(10, 2) NOT NULL
        CONSTRAINT ck_customers_total_charges_nonnegative
        CHECK (total_charges >= 0),

    -- Historical label. NULL for customers that have not churned (yet)
    -- or whose outcome is unknown.
    churn VARCHAR(3)
        CONSTRAINT ck_customers_churn
        CHECK (churn IN ('Yes', 'No'))
);

-- Data received by the prediction service, kept as an immutable snapshot.
CREATE TABLE prediction_requests (
    request_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    customer_id VARCHAR(50) NOT NULL,

    gender VARCHAR(10) NOT NULL
        CONSTRAINT ck_prediction_requests_gender
        CHECK (gender IN ('Male', 'Female')),

    senior_citizen SMALLINT NOT NULL
        CONSTRAINT ck_prediction_requests_senior_citizen
        CHECK (senior_citizen IN (0, 1)),

    partner VARCHAR(3) NOT NULL
        CONSTRAINT ck_prediction_requests_partner
        CHECK (partner IN ('Yes', 'No')),

    dependents VARCHAR(3) NOT NULL
        CONSTRAINT ck_prediction_requests_dependents
        CHECK (dependents IN ('Yes', 'No')),

    phone_service VARCHAR(3) NOT NULL
        CONSTRAINT ck_prediction_requests_phone_service
        CHECK (phone_service IN ('Yes', 'No')),

    multiple_lines VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_multiple_lines
        CHECK (multiple_lines IN ('Yes', 'No', 'No phone service')),

    internet_service VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_internet_service
        CHECK (internet_service IN ('Fiber optic', 'DSL', 'No')),

    online_security VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_online_security
        CHECK (online_security IN ('Yes', 'No', 'No internet service')),

    online_backup VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_online_backup
        CHECK (online_backup IN ('Yes', 'No', 'No internet service')),

    device_protection VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_device_protection
        CHECK (device_protection IN ('Yes', 'No', 'No internet service')),

    tech_support VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_tech_support
        CHECK (tech_support IN ('Yes', 'No', 'No internet service')),

    streaming_tv VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_streaming_tv
        CHECK (streaming_tv IN ('Yes', 'No', 'No internet service')),

    streaming_movies VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_streaming_movies
        CHECK (streaming_movies IN ('Yes', 'No', 'No internet service')),

    contract VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_contract
        CHECK (contract IN ('Month-to-month', 'Two year', 'One year')),

    paperless_billing VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_paperless_billing
        CHECK (paperless_billing IN ('Yes', 'No')),

    payment_method VARCHAR(50) NOT NULL
        CONSTRAINT ck_prediction_requests_payment_method
        CHECK (payment_method IN (
            'Electronic check',
            'Mailed check',
            'Bank transfer (automatic)',
            'Credit card (automatic)'
        )),

    tenure INTEGER NOT NULL
        CONSTRAINT ck_prediction_requests_tenure_nonnegative
        CHECK (tenure >= 0),

    monthly_charges DECIMAL(10, 2) NOT NULL
        CONSTRAINT ck_prediction_requests_monthly_charges_nonnegative
        CHECK (monthly_charges >= 0),

    total_charges DECIMAL(10, 2) NOT NULL
        CONSTRAINT ck_prediction_requests_total_charges_nonnegative
        CHECK (total_charges >= 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_prediction_requests_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON DELETE CASCADE
);

-- Model prediction results linked to the request that produced them.
CREATE TABLE predictions (
    prediction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    request_id BIGINT NOT NULL,

    churn_prediction VARCHAR(3) NOT NULL
        CONSTRAINT ck_predictions_churn_prediction
        CHECK (churn_prediction IN ('Yes', 'No')),

    churn_probability DECIMAL(5, 4) NOT NULL
        CONSTRAINT ck_predictions_churn_probability
        CHECK (churn_probability BETWEEN 0 AND 1),

    decision_threshold DECIMAL(5, 4) NOT NULL
        CONSTRAINT ck_predictions_decision_threshold
        CHECK (decision_threshold BETWEEN 0 AND 1),

    model_version VARCHAR(50) NOT NULL,

    ml_request_id VARCHAR(64),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_predictions_request
        FOREIGN KEY (request_id)
        REFERENCES prediction_requests (request_id)
        ON DELETE CASCADE
);
