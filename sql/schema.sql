CREATE SCHEMA IF NOT EXISTS "{{SCHEMA}}";

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."customers_dim" (
    customer_id INT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    signup_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."products_dim" (
    product_id INT PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."date_dim" (
    date DATE PRIMARY KEY,
    day INT NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    quarter INT NOT NULL,
    year INT NOT NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."fact_sales" (
    order_id INT NOT NULL,
    customer_id INT NOT NULL,
    product_id INT NOT NULL,
    date DATE NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    revenue NUMERIC(12, 2) NOT NULL CHECK (revenue >= 0),
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_fact_customer FOREIGN KEY (customer_id)
        REFERENCES "{{SCHEMA}}"."customers_dim" (customer_id),
    CONSTRAINT fk_fact_product FOREIGN KEY (product_id)
        REFERENCES "{{SCHEMA}}"."products_dim" (product_id),
    CONSTRAINT fk_fact_date FOREIGN KEY (date)
        REFERENCES "{{SCHEMA}}"."date_dim" (date)
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."staging_sales_events" (
    event_id VARCHAR(64) PRIMARY KEY,
    order_id INT NOT NULL,
    customer_id INT NOT NULL,
    customer_name VARCHAR(150) NOT NULL,
    customer_city VARCHAR(100) NOT NULL,
    customer_signup_date DATE NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    quantity INT NOT NULL CHECK (quantity > 0),
    order_date DATE NOT NULL,
    event_time TIMESTAMP NOT NULL,
    source VARCHAR(50) NOT NULL DEFAULT 'kafka',
    processed_at TIMESTAMP NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."revenue_forecast" (
    forecast_date DATE PRIMARY KEY,
    predicted_revenue NUMERIC(12, 2) NOT NULL CHECK (predicted_revenue >= 0),
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."order_forecast" (
    forecast_date DATE PRIMARY KEY,
    predicted_orders INT NOT NULL CHECK (predicted_orders >= 0),
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."category_forecast" (
    forecast_period_start DATE NOT NULL,
    forecast_period_end DATE NOT NULL,
    category VARCHAR(100) NOT NULL,
    predicted_revenue NUMERIC(12, 2) NOT NULL CHECK (predicted_revenue >= 0),
    predicted_quantity INT NOT NULL CHECK (predicted_quantity >= 0),
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (forecast_period_start, forecast_period_end, category)
);

CREATE TABLE IF NOT EXISTS "{{SCHEMA}}"."product_forecast" (
    forecast_period_start DATE NOT NULL,
    forecast_period_end DATE NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    predicted_quantity INT NOT NULL CHECK (predicted_quantity >= 0),
    predicted_revenue NUMERIC(12, 2) NOT NULL CHECK (predicted_revenue >= 0),
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (forecast_period_start, forecast_period_end, product_name)
);
