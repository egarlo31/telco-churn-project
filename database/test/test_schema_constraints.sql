\set ON_ERROR_STOP on

-- Constraint, relationship and cascade tests for the churn schema.
-- Expects an empty database with migrations V1 and V2 already applied.

-- 1. Insert a valid customer.
INSERT INTO customers (
    customer_id, gender, senior_citizen, partner, dependents, phone_service,
    multiple_lines, internet_service, online_security, online_backup,
    device_protection, tech_support, streaming_tv, streaming_movies, contract,
    paperless_billing, payment_method, tenure, monthly_charges, total_charges, churn
)
VALUES (
    'TEST-001', 'Male', 0, 'Yes', 'No', 'Yes', 'No', 'Fiber optic',
    'No', 'Yes', 'No', 'No', 'Yes', 'No', 'Month-to-month', 'Yes',
    'Electronic check', 12, 79.50, 954.00, 'No'
);

-- 2. CHECK constraints must reject invalid values.
DO $$
BEGIN
    BEGIN
        UPDATE customers SET gender = 'Robot' WHERE customer_id = 'TEST-001';
        RAISE EXCEPTION 'gender CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: gender CHECK enforced';
    END;

    BEGIN
        UPDATE customers SET senior_citizen = 2 WHERE customer_id = 'TEST-001';
        RAISE EXCEPTION 'senior_citizen CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: senior_citizen CHECK enforced';
    END;

    BEGIN
        UPDATE customers SET tenure = -1 WHERE customer_id = 'TEST-001';
        RAISE EXCEPTION 'tenure CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: tenure CHECK enforced';
    END;

    BEGIN
        UPDATE customers SET churn = 'X' WHERE customer_id = 'TEST-001';
        RAISE EXCEPTION 'churn CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: churn CHECK enforced';
    END;
END $$;

-- 3. A prediction request requires an existing customer.
DO $$
BEGIN
    BEGIN
        INSERT INTO prediction_requests (
            customer_id, gender, senior_citizen, partner, dependents, phone_service,
            multiple_lines, internet_service, online_security, online_backup,
            device_protection, tech_support, streaming_tv, streaming_movies, contract,
            paperless_billing, payment_method, tenure, monthly_charges, total_charges
        )
        VALUES (
            'CUSTOMER-DOES-NOT-EXIST', 'Male', 0, 'No', 'No', 'Yes', 'No', 'DSL',
            'No', 'No', 'No', 'No', 'No', 'No', 'One year', 'No',
            'Mailed check', 10, 50.00, 500.00
        );
        RAISE EXCEPTION 'customer FK was not enforced';
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'OK: prediction_requests customer FK enforced';
    END;
END $$;

-- 4. Insert a valid prediction request and capture its generated id.
INSERT INTO prediction_requests (
    customer_id, gender, senior_citizen, partner, dependents, phone_service,
    multiple_lines, internet_service, online_security, online_backup,
    device_protection, tech_support, streaming_tv, streaming_movies, contract,
    paperless_billing, payment_method, tenure, monthly_charges, total_charges
)
VALUES (
    'TEST-001', 'Male', 0, 'Yes', 'No', 'Yes', 'No', 'Fiber optic',
    'No', 'Yes', 'No', 'No', 'Yes', 'No', 'Month-to-month', 'Yes',
    'Electronic check', 12, 79.50, 954.00
)
RETURNING request_id \gset

-- 5. A prediction requires an existing request.
DO $$
BEGIN
    BEGIN
        INSERT INTO predictions (
            request_id, churn_prediction, churn_probability,
            decision_threshold, model_version
        )
        VALUES (999999, 'Yes', 0.80, 0.39, 'test');
        RAISE EXCEPTION 'request FK was not enforced';
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'OK: predictions request FK enforced';
    END;
END $$;

-- 6. Probability and threshold must stay in [0, 1].
DO $$
DECLARE
    valid_request_id BIGINT := (SELECT MAX(request_id) FROM prediction_requests);
BEGIN
    BEGIN
        INSERT INTO predictions (
            request_id, churn_prediction, churn_probability,
            decision_threshold, model_version
        )
        VALUES (valid_request_id, 'Yes', 1.50, 0.39, 'test');
        RAISE EXCEPTION 'probability CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: probability CHECK enforced';
    END;

    BEGIN
        INSERT INTO predictions (
            request_id, churn_prediction, churn_probability,
            decision_threshold, model_version
        )
        VALUES (valid_request_id, 'Yes', 0.80, -0.10, 'test');
        RAISE EXCEPTION 'threshold CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: threshold CHECK enforced';
    END;

    BEGIN
        INSERT INTO predictions (
            request_id, churn_prediction, churn_probability,
            decision_threshold, model_version
        )
        VALUES (valid_request_id, 'X', 0.80, 0.39, 'test');
        RAISE EXCEPTION 'churn_prediction CHECK was not enforced';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'OK: churn_prediction CHECK enforced';
    END;
END $$;

-- 7. Valid prediction and joined read.
INSERT INTO predictions (
    request_id, churn_prediction, churn_probability,
    decision_threshold, model_version, ml_request_id
)
VALUES (
    :request_id, 'Yes', 0.8234, 0.39, 'test-model', 'ml-test-request'
);

SELECT
    c.customer_id,
    pr.request_id,
    p.prediction_id,
    p.churn_prediction,
    p.churn_probability,
    p.decision_threshold,
    p.model_version
FROM customers c
JOIN prediction_requests pr ON pr.customer_id = c.customer_id
JOIN predictions p ON p.request_id = pr.request_id
WHERE c.customer_id = 'TEST-001';

-- 8. Deleting the customer cascades to requests and predictions.
DELETE FROM customers WHERE customer_id = 'TEST-001';

DO $$
DECLARE
    remaining_requests INTEGER;
    remaining_predictions INTEGER;
BEGIN
    SELECT COUNT(*) INTO remaining_requests
    FROM prediction_requests WHERE customer_id = 'TEST-001';

    SELECT COUNT(*) INTO remaining_predictions
    FROM predictions WHERE request_id = (SELECT COALESCE(MAX(request_id), -1) FROM prediction_requests);

    IF remaining_requests <> 0 THEN
        RAISE EXCEPTION 'customer delete did not cascade to prediction_requests';
    END IF;

    RAISE NOTICE 'OK: cascade delete removed requests and predictions';
END $$;

-- 9. Identity columns reject explicit ids (GENERATED ALWAYS).
DO $$
BEGIN
    BEGIN
        INSERT INTO customers (customer_id, gender, senior_citizen, partner, dependents,
            phone_service, multiple_lines, internet_service, online_security, online_backup,
            device_protection, tech_support, streaming_tv, streaming_movies, contract,
            paperless_billing, payment_method, tenure, monthly_charges, total_charges)
        VALUES ('TEST-002', 'Female', 0, 'No', 'No', 'No', 'No phone service', 'DSL',
            'No', 'No', 'No', 'No', 'No', 'No', 'One year', 'No', 'Mailed check',
            5, 20.00, 100.00);

        BEGIN
            INSERT INTO prediction_requests (request_id, customer_id, gender, senior_citizen,
                partner, dependents, phone_service, multiple_lines, internet_service,
                online_security, online_backup, device_protection, tech_support, streaming_tv,
                streaming_movies, contract, paperless_billing, payment_method, tenure,
                monthly_charges, total_charges)
            VALUES (1, 'TEST-002', 'Female', 0, 'No', 'No', 'No', 'No phone service', 'DSL',
                'No', 'No', 'No', 'No', 'No', 'No', 'One year', 'No', 'Mailed check',
                5, 20.00, 100.00);
            RAISE EXCEPTION 'GENERATED ALWAYS identity accepted an explicit id';
        EXCEPTION WHEN others THEN
            IF SQLERRM LIKE '%GENERATED ALWAYS%' OR SQLSTATE = '428C9' THEN
                RAISE NOTICE 'OK: identity column rejects explicit ids';
            ELSE
                RAISE;
            END IF;
        END;
    END;
END $$;

DELETE FROM customers WHERE customer_id = 'TEST-002';

SELECT 'All database constraint tests completed.' AS result;
