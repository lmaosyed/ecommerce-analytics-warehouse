# Architecture

Build a reproducible retail analytics pipeline from raw records to a PostgreSQL star schema and dashboards.

## Data flow

Raw batch or Kafka event → validation and transformation → dimension/fact tables → analytics and forecasts.

## Code map

`src/ecommerce_dw/` contains transformations, forecasting, loading, and streaming; `scripts/` exposes CLI tasks; `sql/` defines the warehouse; `airflow/dags/` orchestrates jobs; `app.py` is the dashboard.

## Boundaries

The default generator creates synthetic customers and transactions. Configure PGHOST, PGPORT, PGDATABASE, PGUSER, and PGPASSWORD, then omit --skip-load to load PostgreSQL. Kafka/Airflow/NiFi are optional integration paths and need their own runtime checks. The Compose credentials are local demo defaults.
