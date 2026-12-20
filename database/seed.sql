-- Development seed data.
--
-- Load after the schema exists (Flyway migrations applied):
--   psql -h localhost -p 5433 -U telco_app -d telco_churn -f database/seed.sql
-- or through the Makefile:
--   make seed
--
-- Idempotent: re-running does not duplicate rows.

INSERT INTO customers (
    customer_id, gender, senior_citizen, partner, dependents, phone_service,
    multiple_lines, internet_service, online_security, online_backup,
    device_protection, tech_support, streaming_tv, streaming_movies, contract,
    paperless_billing, payment_method, tenure, monthly_charges, total_charges, churn
)
VALUES
    ('7590-VHVEG', 'Female', 0, 'Yes', 'No', 'No', 'No phone service', 'DSL',
     'No', 'Yes', 'No', 'No', 'No', 'No', 'Month-to-month', 'Yes',
     'Electronic check', 1, 29.85, 29.85, 'No'),
    ('5575-GNVDE', 'Male', 0, 'No', 'No', 'Yes', 'No', 'DSL',
     'Yes', 'No', 'Yes', 'No', 'No', 'No', 'One year', 'No',
     'Mailed check', 34, 56.95, 1889.50, 'No'),
    ('3668-QPYBK', 'Male', 0, 'No', 'No', 'Yes', 'No', 'DSL',
     'Yes', 'Yes', 'No', 'No', 'No', 'No', 'Month-to-month', 'Yes',
     'Mailed check', 2, 53.85, 108.15, 'Yes'),
    ('7795-CFOCW', 'Male', 0, 'No', 'No', 'No', 'No phone service', 'DSL',
     'Yes', 'Yes', 'Yes', 'No', 'No', 'No', 'One year', 'No',
     'Bank transfer (automatic)', 45, 42.30, 1840.75, 'No'),
    ('9237-HQITU', 'Female', 0, 'No', 'No', 'Yes', 'No', 'Fiber optic',
     'No', 'No', 'No', 'No', 'No', 'No', 'Month-to-month', 'Yes',
     'Electronic check', 2, 70.70, 151.65, 'Yes')
ON CONFLICT (customer_id) DO NOTHING;
