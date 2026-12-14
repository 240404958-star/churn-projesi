-- Kurulumu tekrar calistirabilmek icin eski tablolari sil
DROP TABLE IF EXISTS predictions, model_runs, services, accounts,
    customers, contract_types, payment_methods, internet_types CASCADE;

-- Sozluk (lookup) tablolari
CREATE TABLE contract_types (
    contract_type_id SERIAL PRIMARY KEY,
    name VARCHAR(30) UNIQUE NOT NULL
);

CREATE TABLE payment_methods (
    payment_method_id SERIAL PRIMARY KEY,
    name VARCHAR(40) UNIQUE NOT NULL
);

CREATE TABLE internet_types (
    internet_type_id SERIAL PRIMARY KEY,
    name VARCHAR(20) UNIQUE NOT NULL
);

-- Musteri bilgileri
CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    gender VARCHAR(10) NOT NULL,
    senior_citizen BOOLEAN NOT NULL,
    partner BOOLEAN NOT NULL,
    dependents BOOLEAN NOT NULL
);

-- Sozlesme, odeme ve churn
CREATE TABLE accounts (
    customer_id VARCHAR(20) PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    tenure_months INTEGER NOT NULL CHECK (tenure_months >= 0),
    contract_type_id INTEGER NOT NULL
        REFERENCES contract_types(contract_type_id),
    payment_method_id INTEGER NOT NULL
        REFERENCES payment_methods(payment_method_id),
    paperless_billing BOOLEAN NOT NULL,
    monthly_charges NUMERIC(8,2) NOT NULL,
    total_charges NUMERIC(10,2),
    churn BOOLEAN NOT NULL
);

-- Alinan hizmetler
CREATE TABLE services (
    customer_id VARCHAR(20) PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    phone_service BOOLEAN NOT NULL,
    multiple_lines VARCHAR(20) NOT NULL,
    internet_type_id INTEGER NOT NULL
        REFERENCES internet_types(internet_type_id),
    online_security VARCHAR(20) NOT NULL,
    online_backup VARCHAR(20) NOT NULL,
    device_protection VARCHAR(20) NOT NULL,
    tech_support VARCHAR(20) NOT NULL,
    streaming_tv VARCHAR(20) NOT NULL,
    streaming_movies VARCHAR(20) NOT NULL
);

-- Her model egitiminin karnesi
CREATE TABLE model_runs (
    run_id SERIAL PRIMARY KEY,
    model_name VARCHAR(50) NOT NULL,
    run_at TIMESTAMP NOT NULL DEFAULT NOW(),
    train_size INTEGER,
    test_size INTEGER,
    accuracy NUMERIC(5,4),
    precision_score NUMERIC(5,4),
    recall NUMERIC(5,4),
    f1_score NUMERIC(5,4),
    params JSONB
);

-- Her musteri icin modelin tahmini
CREATE TABLE predictions (
    prediction_id SERIAL PRIMARY KEY,
    run_id INTEGER NOT NULL
        REFERENCES model_runs(run_id) ON DELETE CASCADE,
    customer_id VARCHAR(20) NOT NULL
        REFERENCES customers(customer_id),
    churn_probability NUMERIC(5,4) NOT NULL,
    predicted_churn BOOLEAN NOT NULL,
    predicted_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (run_id, customer_id)
);

-- Sik sorgulanacak sutunlar icin indeksler
CREATE INDEX idx_accounts_contract ON accounts(contract_type_id);
CREATE INDEX idx_predictions_customer ON predictions(customer_id);