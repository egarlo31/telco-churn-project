-- Operational queries used to inspect the churn platform data.
-- Run with: psql -h localhost -p 5433 -U telco_app -d telco_churn -f database/queries.sql

-- 1. Customer count and historical churn distribution.
SELECT
    COUNT(*) AS customers,
    COUNT(*) FILTER (WHERE churn = 'Yes') AS churned,
    COUNT(*) FILTER (WHERE churn = 'No') AS retained,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE churn = 'Yes') / NULLIF(COUNT(*), 0),
        2
    ) AS churn_percentage
FROM customers;

-- 2. Prediction volume per day with average probability.
SELECT
    DATE_TRUNC('day', p.created_at) AS day,
    COUNT(*) AS predictions,
    ROUND(AVG(p.churn_probability), 4) AS avg_probability,
    COUNT(*) FILTER (WHERE p.churn_prediction = 'Yes') AS flagged_as_churn
FROM predictions p
GROUP BY 1
ORDER BY 1 DESC;

-- 3. Latest prediction for each customer.
SELECT DISTINCT ON (pr.customer_id)
    pr.customer_id,
    pr.request_id,
    p.prediction_id,
    p.churn_probability,
    p.churn_prediction,
    p.decision_threshold,
    p.model_version,
    p.created_at
FROM prediction_requests pr
JOIN predictions p ON p.request_id = pr.request_id
ORDER BY pr.customer_id, p.created_at DESC;

-- 4. High-risk customers (latest score above the stored threshold).
WITH latest AS (
    SELECT DISTINCT ON (pr.customer_id)
        pr.customer_id,
        p.churn_probability,
        p.churn_prediction,
        p.decision_threshold,
        p.created_at
    FROM prediction_requests pr
    JOIN predictions p ON p.request_id = pr.request_id
    ORDER BY pr.customer_id, p.created_at DESC
)
SELECT *
FROM latest
WHERE churn_probability >= decision_threshold
ORDER BY churn_probability DESC;

-- 5. Requests without a stored prediction (should be empty because the
--    Spring Boot service persists both in a single transaction).
SELECT pr.request_id, pr.customer_id, pr.created_at
FROM prediction_requests pr
LEFT JOIN predictions p ON p.request_id = pr.request_id
WHERE p.prediction_id IS NULL;
