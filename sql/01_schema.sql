DROP TABLE IF EXISTS predictions;
DROP TABLE IF EXISTS churn_details;
DROP TABLE IF EXISTS contracts;
DROP TABLE IF EXISTS services;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS locations;

CREATE TABLE locations (
    zip_code    INTEGER PRIMARY KEY,
    city        VARCHAR(60) NOT NULL,
    state       VARCHAR(40) NOT NULL,
    country     VARCHAR(40) NOT NULL,
    latitude    NUMERIC(10,6),
    longitude   NUMERIC(10,6),
    population  INTEGER
);

CREATE TABLE customers (
    customer_id           VARCHAR(20) PRIMARY KEY,
    gender                VARCHAR(10) NOT NULL,
    age                   SMALLINT NOT NULL,
    under_30              VARCHAR(3) NOT NULL,
    senior_citizen        VARCHAR(3) NOT NULL,
    married               VARCHAR(3) NOT NULL,
    dependents            VARCHAR(3) NOT NULL,
    number_of_dependents  SMALLINT NOT NULL,
    zip_code              INTEGER NOT NULL REFERENCES locations(zip_code),
    referred_a_friend     VARCHAR(3) NOT NULL,
    number_of_referrals   SMALLINT NOT NULL,
    tenure_months         INTEGER NOT NULL,
    quarter               VARCHAR(10)
);

CREATE TABLE services (
    customer_id                       VARCHAR(20) PRIMARY KEY REFERENCES customers(customer_id),
    phone_service                     VARCHAR(3) NOT NULL,
    avg_monthly_long_distance_charges NUMERIC(8,2),
    multiple_lines                    VARCHAR(3),
    internet_service                  VARCHAR(3) NOT NULL,
    internet_type                     VARCHAR(20),
    avg_monthly_gb_download           NUMERIC(8,2),
    online_security                   VARCHAR(3),
    online_backup                     VARCHAR(3),
    device_protection_plan            VARCHAR(3),
    premium_tech_support              VARCHAR(3),
    streaming_tv                      VARCHAR(3),
    streaming_movies                  VARCHAR(3),
    streaming_music                   VARCHAR(3),
    unlimited_data                    VARCHAR(3)
);

CREATE TABLE contracts (
    customer_id                 VARCHAR(20) PRIMARY KEY REFERENCES customers(customer_id),
    offer                       VARCHAR(20),
    contract_type               VARCHAR(20) NOT NULL,
    paperless_billing           VARCHAR(3) NOT NULL,
    payment_method              VARCHAR(40) NOT NULL,
    monthly_charge              NUMERIC(8,2) NOT NULL,
    total_charges               NUMERIC(10,2),
    total_refunds               NUMERIC(8,2),
    total_extra_data_charges    NUMERIC(8,2),
    total_long_distance_charges NUMERIC(10,2),
    total_revenue               NUMERIC(10,2),
    churn_label                 VARCHAR(3) NOT NULL
);

CREATE TABLE churn_details (
    customer_id         VARCHAR(20) PRIMARY KEY REFERENCES customers(customer_id),
    customer_status     VARCHAR(20) NOT NULL,
    churn_score         SMALLINT,
    cltv                INTEGER,
    satisfaction_score  SMALLINT,
    churn_category      VARCHAR(40),
    churn_reason        VARCHAR(80)
);

CREATE TABLE predictions (
    prediction_id      SERIAL PRIMARY KEY,
    customer_id        VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    model_name         VARCHAR(50) NOT NULL,
    predicted_label    VARCHAR(3) NOT NULL,
    churn_probability  NUMERIC(5,4),
    created_at         TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_contracts_churn ON contracts(churn_label);
CREATE INDEX idx_customers_zip ON customers(zip_code);
CREATE INDEX idx_predictions_customer ON predictions(customer_id);