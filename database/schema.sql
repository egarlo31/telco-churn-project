-- Stores the original customer attributes used by the churn system

CREATE TABLE customers(
    customer_id VARCHAR(50) PRIMARY KEY,

    gender VARCHAR(10) NOT NULL
        CONSTRAINT check_customers_gender
        CHECK ( gender IN ('Male', 'Female' )),

    -- SeniorCitizen comes from the original dataset as a binary numeric field
    senior_citizen SMALLINT NOT NULL
        CONSTRAINT check_senior_citizen
        CHECK (senior_citizen IN (0, 1)),

    partner VARCHAR(3) NOT NULL
        CONSTRAINT check_partner
        CHECK (partner IN ('Yes', 'No')),

    dependents VARCHAR(3) NOT NULL
        CONSTRAINT check_dependents
        CHECK (dependents IN ('Yes', 'No')),

    phone_service VARCHAR(3) NOT NULL
        CONSTRAINT check_phone_service
        CHECK (phone_service IN ('Yes', 'No')),

    multiple_lines VARCHAR(50) NOT NULL
        CONSTRAINT check_multiple_lines
        CHECK ( multiple_lines IN ('Yes', 'No','No phone service')),

    internet_service VARCHAR(50) NOT NULL
        CONSTRAINT check_internet_service
        CHECK ( internet_service IN ('Fiber optic','DSL','No')),

    online_security VARCHAR(50) NOT NULL
        CONSTRAINT check_online_security
        CHECK ( online_security IN ('Yes', 'No','No internet service')),

    online_backup VARCHAR(50) NOT NULL
        CONSTRAINT check_online_backup
        CHECK ( online_backup IN ('Yes', 'No','No internet service')),

    device_protection VARCHAR(50) NOT NULL
        CONSTRAINT check_device_protection
        CHECK ( device_protection IN ('Yes', 'No','No internet service')),

    tech_support VARCHAR(50) NOT NULL
        CONSTRAINT check_tech_support
        CHECK ( tech_support IN ('Yes', 'No','No internet service')),

    streaming_tv VARCHAR(50) NOT NULL
        CONSTRAINT check_streaming_tv
        CHECK ( streaming_tv IN ('Yes', 'No','No internet service')),

    streaming_movies VARCHAR(50) NOT NULL
        CONSTRAINT check_streaming_movies
        CHECK ( streaming_movies IN ('Yes', 'No','No internet service')),

    contract VARCHAR(50) NOT NULL
        CONSTRAINT check_contract
        CHECK ( contract IN ('Month-to-month','Two year', 'One year') ),

    paperless_billing VARCHAR(50) NOT NULL
        CONSTRAINT check_paperless_billing
        CHECK ( paperless_billing IN ('Yes', 'No') ),

    payment_method VARCHAR(50) NOT NULL
        CONSTRAINT check_payment_method
        CHECK ( payment_method IN ('Electronic check', 'Mailed check', 'Bank transfer (automatic)','Credit card (automatic)') ),

    tenure INTEGER NOT NULL
        CONSTRAINT check_tenure_nonnegative
        CHECK ( tenure >= 0 ),

    monthly_charges DECIMAL(10,2) NOT NULL
        CONSTRAINT check_monthly_charges_nonnegative
        CHECK ( monthly_charges >= 0 ),

    total_charges DECIMAL(10,2) NOT NULL
        CONSTRAINT check_total_charges_nonnegative
        CHECK ( total_charges >= 0 ),

    churn VARCHAR(3) NOT NULL
        CONSTRAINT check_churn
        CHECK (churn IN ('Yes', 'No'))
);

-- 2. Data received by the prediction service
CREATE TABLE prediction_requests (
    request_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    customer_id VARCHAR(50) NOT NULL,

    gender VARCHAR(10) NOT NULL
        CONSTRAINT check_customers_gender
            CHECK ( gender IN ('Male', 'Female' )),

    -- SeniorCitizen comes from the original dataset as a binary numeric field
    senior_citizen SMALLINT NOT NULL
        CONSTRAINT check_senior_citizen
            CHECK (senior_citizen IN (0, 1)),

    partner VARCHAR(3) NOT NULL
        CONSTRAINT check_partner
            CHECK (partner IN ('Yes', 'No')),

    dependents VARCHAR(3) NOT NULL
        CONSTRAINT check_dependents
            CHECK (dependents IN ('Yes', 'No')),

    phone_service VARCHAR(3) NOT NULL
        CONSTRAINT check_phone_service
            CHECK (phone_service IN ('Yes', 'No')),

    multiple_lines VARCHAR(50) NOT NULL
        CONSTRAINT check_multiple_lines
            CHECK ( multiple_lines IN ('Yes', 'No','No phone service')),

    internet_service VARCHAR(50) NOT NULL
        CONSTRAINT check_internet_service
            CHECK ( internet_service IN ('Fiber optic','DSL','No')),

    online_security VARCHAR(50) NOT NULL
        CONSTRAINT check_online_security
            CHECK ( online_security IN ('Yes', 'No','No internet service')),

    online_backup VARCHAR(50) NOT NULL
        CONSTRAINT check_online_backup
            CHECK ( online_backup IN ('Yes', 'No','No internet service')),

    device_protection VARCHAR(50) NOT NULL
        CONSTRAINT check_device_protection
            CHECK ( device_protection IN ('Yes', 'No','No internet service')),

    tech_support VARCHAR(50) NOT NULL
        CONSTRAINT check_tech_support
            CHECK ( tech_support IN ('Yes', 'No','No internet service')),

    streaming_tv VARCHAR(50) NOT NULL
        CONSTRAINT check_streaming_tv
            CHECK ( streaming_tv IN ('Yes', 'No','No internet service')),

    streaming_movies VARCHAR(50) NOT NULL
        CONSTRAINT check_streaming_movies
            CHECK ( streaming_movies IN ('Yes', 'No','No internet service')),

    contract VARCHAR(50) NOT NULL
        CONSTRAINT check_contract
            CHECK ( contract IN ('Month-to-month','Two year', 'One year') ),

    paperless_billing VARCHAR(50) NOT NULL
        CONSTRAINT check_paperless_billing
            CHECK ( paperless_billing IN ('Yes', 'No') ),

    payment_method VARCHAR(50) NOT NULL
        CONSTRAINT check_payment_method
            CHECK ( payment_method IN ('Electronic check', 'Mailed check', 'Bank transfer (automatic)','Credit card (automatic)') ),

    tenure INTEGER NOT NULL
        CONSTRAINT check_tenure_nonnegative
            CHECK ( tenure >= 0 ),

    monthly_charges DECIMAL(10,2) NOT NULL
        CONSTRAINT check_monthly_charges_nonnegative
            CHECK ( monthly_charges >= 0 ),

    total_charges DECIMAL(10,2) NOT NULL
        CONSTRAINT check_total_charges_nonnegative
            CHECK ( total_charges >= 0 ),

    CONSTRAINT fk_prediction_customer_from_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);

-- 3. Model prediction results
CREATE TABLE predictions (
    prediction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    request_id BIGINT NOT NULL,

    churn_prediction VARCHAR(3) NOT NULL
        CONSTRAINT check_churn_prediction_from_predictions
            CHECK ( churn_prediction IN ('Yes', 'No') ),

    churn_probability DECIMAL(5,4) NOT NULL
        CONSTRAINT check_churn_probability_from_predictions
            CHECK ( churn_probability BETWEEN 0 AND 1),

    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_prediction_customer
        FOREIGN KEY (request_id)
        REFERENCES prediction_requests(request_id)
);

SELECT current_database();
SELECT "current_user"();

SELECT * FROM customers;
SELECT
    COUNT(*) AS rows,
    (
        SELECT COUNT(*)
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'customers'
    ) AS columns
FROM customers;

SELECT * FROM prediction_requests;x
SELECT * FROM predictions;