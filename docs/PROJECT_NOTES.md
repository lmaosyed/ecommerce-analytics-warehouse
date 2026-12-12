> Historical project notes. Paths, versions, and feature descriptions may be outdated; use the repository README for current setup and limitations.

# E-Commerce Analytics Warehouse Platform

A complete advanced data engineering project for e-commerce analytics using:

- Apache NiFi for ingestion
- Apache Airflow for orchestration
- Apache Kafka for simulated real-time transaction streaming
- Pandas for ETL transformations
- PostgreSQL for the warehouse
- Streamlit for the upload and dashboard layer
- Optional future extension: PySpark for larger-scale transformations

## What This Project Does

The platform takes raw e-commerce data, ingests it through a landing zone, transforms it into a star-schema warehouse model, loads PostgreSQL, supports simulated real-time transaction streaming through Kafka, generates future sales predictions, and exposes a dashboard for analytics.

## Architecture

```text
Website Upload / Real Raw Files
            -> NiFi Landing + Routing
            -> Raw Batch Folder
            -> Airflow Batch DAG
            -> Pandas ETL
            -> PostgreSQL Star Schema
            -> Forecasting Layer
            -> Streamlit Dashboard / SQL Analytics

Simulated Live Transactions
            -> Kafka Topic
            -> Kafka Consumer
            -> PostgreSQL Staging Table
            -> Airflow Streaming Consolidation DAG
            -> PostgreSQL Star Schema
```

## Predictive Analytics Layer

The project now includes future analysis, not only historical reporting.

It predicts:

- next 30-day revenue
- next 30-day order volume
- future category performance
- future product demand

The prediction model uses:

- recent moving averages
- trend changes
- weekly seasonality
- recent product and category demand share

Generated prediction outputs:

- `data/processed/revenue_forecast.csv`
- `data/processed/order_forecast.csv`
- `data/processed/category_forecast.csv`
- `data/processed/product_forecast.csv`
- `outputs/prediction_report.md`

PostgreSQL prediction tables:

- `revenue_forecast`
- `order_forecast`
- `category_forecast`
- `product_forecast`

## Supported Raw Data Inputs

The website now exposes two upload modes:

### 1. `Complete List`

This is for one single transaction file.

The app and pipeline support the Online Retail transaction format you already downloaded.

Expected columns:

- `InvoiceNo`
- `StockCode`
- `Description`
- `Quantity`
- `InvoiceDate`
- `UnitPrice`
- `CustomerID`
- `Country`

### 2. `Separate Lists`

This is for datasets that arrive as multiple CSVs instead of one big table.

Supported examples:

- Olist-style files such as customers, orders, order items, and products
- files like `List of Orders.csv` and `Order Details.csv`

## Which Format Should You Use?

### `Complete List`

Use this when you have one single transaction file like your `data.csv`.

Typical columns:

- `InvoiceNo`
- `StockCode`
- `Description`
- `Quantity`
- `InvoiceDate`
- `UnitPrice`
- `CustomerID`
- `Country`

This project will split that one file into:

- customers
- products
- orders
- order_items

Choose this when:

- you downloaded a random retail CSV from Kaggle or UCI
- the data is all in one table
- you still want a proper warehouse and dashboard

### `Separate Lists`

Use this when the dataset already comes in multiple files.

Choose this when:

- you have separate order and detail lists
- you have Olist-style files
- your data is split across multiple CSV files instead of one complete table

## Project Structure

```text
.
|-- app.py
|-- airflow
|   |-- README.md
|   `-- dags
|       `-- ecommerce_warehouse_pipeline.py
|       `-- ecommerce_streaming_consolidation.py
|-- data
|   |-- landing
|   |   `-- latest
|   |-- processed
|   |-- raw
|   `-- raw_batches
|       `-- latest
|-- docker
|   |-- airflow
|   |-- postgres
|   `-- streamlit
|-- nifi
|   `-- FLOW_SETUP.md
|-- outputs
|-- scripts
|   |-- consolidate_stream_events.py
|   |-- consume_stream_events.py
|   |-- generate_data.py
|   |-- produce_stream_events.py
|   |-- run_etl.py
|   `-- run_uploaded_batch.py
|-- sql
|   |-- analytical_queries.sql
|   `-- schema.sql
`-- src
    `-- ecommerce_dw
        |-- adapters.py
        |-- config.py
        |-- dashboard.py
        |-- etl.py
        |-- forecasting.py
        |-- pipeline.py
        |-- postgres.py
        `-- streaming.py
```

## Core Warehouse Model

### Fact table

- `fact_sales`
  - order_id
  - customer_id
  - product_id
  - date
  - quantity
  - revenue

### Dimension tables

- `customers_dim`
- `products_dim`
- `date_dim`

### Streaming staging table

- `staging_sales_events`

### Prediction tables

- `revenue_forecast`
- `order_forecast`
- `category_forecast`
- `product_forecast`

## How Each Tool Is Used

### Apache NiFi

NiFi handles ingestion from the landing folder and routes valid uploaded raw files into the Airflow batch folder.

See: `nifi/FLOW_SETUP.md`

### Apache Airflow

Airflow orchestrates the pipeline execution.

The batch DAG:

- reads the latest uploaded batch
- normalizes raw files into the warehouse model
- runs the Pandas ETL
- generates future revenue, order, product, and category forecasts
- writes processed outputs
- loads PostgreSQL
- reapplies any staged Kafka events after a batch reload

The streaming DAG:

- reads staged Kafka events from PostgreSQL
- upserts new customers, products, and dates
- merges live transaction rows into `fact_sales`

See: `airflow/dags/ecommerce_warehouse_pipeline.py`
and `airflow/dags/ecommerce_streaming_consolidation.py`

### Apache Kafka

Kafka adds a simulated streaming layer to the project.

It is used to:

- publish live e-commerce transaction events
- consume them continuously into PostgreSQL staging
- consolidate them into the warehouse through Airflow

This lets the project demonstrate both batch and near real-time ingestion patterns.

### Pandas

Pandas performs the implemented ETL transformations:

- schema validation
- duplicate removal
- missing value handling
- date standardization
- revenue calculation
- star-schema table generation
- forecast feature preparation and prediction calculations

### PostgreSQL

PostgreSQL stores both:

- the final warehouse schema defined in `sql/schema.sql`
- the streaming staging table used before Airflow consolidation
- prediction tables for future revenue, orders, category performance, and product demand

### Streamlit

The website lets a user upload raw files, shows progress while the ETL runs, and displays a dashboard with:

- total revenue
- top selling products
- monthly revenue trends
- most active customers
- category-wise sales performance
- predicted future revenue
- predicted future order count
- predicted product and category demand

## Run The Web App

```bash
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Run With Docker

This repo now includes a Docker stack for:

- PostgreSQL
- Kafka
- Kafka consumer
- Airflow webserver
- Airflow scheduler
- NiFi
- Streamlit

Start the stack:

```bash
docker compose up --build
```

Useful URLs after startup:

- Streamlit app: `http://localhost:8501`
- Airflow UI: `http://localhost:8080`
- NiFi UI: `https://localhost:8443/nifi`
- Kafka broker for host-side testing: `localhost:9092`

Default credentials:

- Airflow: `airflow / airflow`
- NiFi: `admin / adminadminadmin`
- PostgreSQL: `postgres / postgres`

To stop:

```bash
docker compose down
```

## Run The Standalone Batch Pipeline

For a folder of uploaded files:

```bash
python scripts/run_uploaded_batch.py \
  --dataset-type online_retail \
  --input-dir data/raw_batches/latest \
  --processed-dir data/processed \
  --output-dir outputs
```

To also load PostgreSQL:

```bash
export PGHOST=localhost
export PGPORT=5432
export PGDATABASE=ecommerce_dw
export PGUSER=postgres
export PGPASSWORD=postgres
export PGSCHEMA=analytics_dw
python scripts/run_uploaded_batch.py \
  --dataset-type online_retail \
  --input-dir data/raw_batches/latest \
  --processed-dir data/processed \
  --output-dir outputs \
  --load-postgres
```

## Run The Streaming Demo

The streaming layer assumes the warehouse has already been built at least once so that `customers_dim.csv` and `products_dim.csv` exist.

Publish 25 simulated live transactions to Kafka:

```bash
python scripts/produce_stream_events.py --count 25 --delay-ms 150
```

Continuously consume Kafka events into PostgreSQL staging:

```bash
python scripts/consume_stream_events.py
```

Manually consolidate staged events into the warehouse:

```bash
python scripts/consolidate_stream_events.py
```

With Docker running, the consumer service is already started for you. To publish sample events into the containerized Kafka broker, run:

```bash
docker compose exec streamlit python scripts/produce_stream_events.py --count 25 --delay-ms 150
```

To trigger the Airflow streaming DAG manually:

```bash
docker compose exec airflow-webserver airflow dags trigger ecommerce_streaming_consolidation
```

## Run The Original Demo ETL

Generate synthetic raw data:

```bash
python scripts/generate_data.py
```

Transform only:

```bash
python scripts/run_etl.py --skip-load
```

## Output Artifacts

### Cleaned and warehouse-ready CSVs

Written to `data/processed`:

- `customers_clean.csv`
- `products_clean.csv`
- `orders_clean.csv`
- `order_items_clean.csv`
- `customers_dim.csv`
- `products_dim.csv`
- `date_dim.csv`
- `fact_sales.csv`
- `revenue_forecast.csv`
- `order_forecast.csv`
- `category_forecast.csv`
- `product_forecast.csv`

### Reports

Written to `outputs`:

- `sample_insights.md`
- `data_quality_report.md`
- `prediction_report.md`

## Real Dataset Recommendation

Best fit for this project:

- Olist Brazilian E-Commerce Public Dataset on Kaggle
- Online Retail transaction dataset from Kaggle / UCI for single-file testing

Why it fits:

- contains real e-commerce transactional structure
- has customers, orders, order items, and products
- maps naturally into the warehouse design used in this project
- The Online Retail dataset is useful when you only have one transaction file and want the adapter to derive the warehouse tables automatically.
- The Kafka layer uses simulated live events generated from the existing warehouse-ready customer and product dimensions.

## Notes

- Olist does not include customer names or emails, so the adapter generates stable placeholder values for dashboard display.
- Olist order items do not have a direct quantity column; quantity is inferred by counting repeated order-product rows.
- PySpark is intentionally left optional; the implemented path uses Pandas for simplicity and local execution.
- Your downloaded `data.csv` was copied into `data/landing/latest` and `data/raw_batches/latest` so you can test the single-file dataset path immediately.
- A Kafka consumer writes incoming events to `staging_sales_events`, and Airflow consolidates those staged rows into the star schema every minute.
- Forecasts are intentionally explainable instead of black-box: they use trend, moving average, and recent demand share so the method can be clearly defended in a classroom demo.
