-- 1. Insert customer
INSERT INTO customers (
    customer_id,
    gender,
    senior_citizen,
    partner,
    dependents,
    phone_service,
    multiple_lines,
    internet_service,
    online_security,
    online_backup,
    device_protection,
    tech_support,
    streaming_tv,
    streaming_movies,
    contract,
    paperless_billing,
    payment_method,
    tenure,
    monthly_charges,
    total_charges,
    churn
)
VALUES (
           'REL-001',
           'Male',
           0,
           'Yes',
           'No',
           'Yes',
           'No',
           'Fiber optic',
           'No',
           'Yes',
           'No',
           'No',
           'Yes',
           'No',
           'Month-to-month',
           'Yes',
           'Electronic check',
           12,
           79.50,
           954.00,
           'No'
       );

SELECT * FROM customers
WHERE customer_id = 'REL-001';

SELECT * FROM prediction_requests
WHERE customer_id = 'REL-001';

INSERT INTO prediction_requests (
    customer_id,
    gender,
    senior_citizen,
    partner,
    dependents,
    phone_service,
    multiple_lines,
    internet_service,
    online_security,
    online_backup,
    device_protection,
    tech_support,
    streaming_tv,
    streaming_movies,
    contract,
    paperless_billing,
    payment_method,
    tenure,
    monthly_charges,
    total_charges
)
VALUES (
           'REL-001',
           'Male',
           0,
           'Yes',
           'No',
           'Yes',
           'No',
           'Fiber optic',
           'No',
           'Yes',
           'No',
           'No',
           'Yes',
           'No',
           'Month-to-month',
           'Yes',
           'Electronic check',
           12,
           79.50,
           954.00
       )
RETURNING request_id;

INSERT INTO predictions (
    request_id,
    churn_prediction,
    churn_probability
)
VALUES (
           1,
           'Yes',
           0.8234
       );

SELECT
    c.customer_id,
    pr.request_id,
    p.prediction_id,
    p.churn_prediction,
    p.churn_probability,
    p.created_at
FROM customers c
         JOIN prediction_requests pr
              ON pr.customer_id = c.customer_id
         JOIN predictions p
              ON p.request_id = pr.request_id
WHERE c.customer_id = 'REL-001';

INSERT INTO prediction_requests (
    customer_id,
    gender,
    senior_citizen,
    partner,
    dependents,
    phone_service,
    multiple_lines,
    internet_service,
    online_security,
    online_backup,
    device_protection,
    tech_support,
    streaming_tv,
    streaming_movies,
    contract,
    paperless_billing,
    payment_method,
    tenure,
    monthly_charges,
    total_charges
)
VALUES (
           'CUSTOMER-DOES-NOT-EXIST',
           'Male',
           0,
           'No',
           'No',
           'Yes',
           'No',
           'DSL',
           'No',
           'No',
           'No',
           'No',
           'No',
           'No',
           'One year',
           'No',
           'Mailed check',
           10,
           50.00,
           500.00
       );

-- 1. Delete predictions associated with the customer's requests
DELETE FROM predictions
WHERE request_id IN (
    SELECT request_id
    FROM prediction_requests
    WHERE customer_id = 'REL-001'
);

-- 2. Delete prediction requests
DELETE FROM prediction_requests
WHERE customer_id = 'REL-001';

-- 3. Delete customer
DELETE FROM customers
WHERE customer_id = 'REL-001';

SELECT *
FROM customers
WHERE customer_id = 'REL-001';

SELECT *
FROM prediction_requests
WHERE customer_id = 'REL-001';